"""Teste de ponta a ponta com o `docker compose up` rodando (Track + RabbitMQ + Prometheus + Grafana).

Simula o sensor, confere os eventos nas filas demo.fleet/demo.finance/demo.customer contra o schema,
publica CargaExpedida (WMS), MotoristaEscalado (People) e ViagemIniciada (Fleet) no envelope corporativo,
registra um sinistro e verifica a DLQ, o Prometheus e o Grafana.

Uso:
    python -m scripts.teste_ponta_a_ponta
So usa a biblioteca padrao + jsonschema (requirements.txt).
"""

import base64
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import jsonschema

TRACK = "http://localhost:8003"
RABBIT = "http://localhost:15672/api"
PROMETHEUS = "http://localhost:9090/api/v1"
GRAFANA = "http://localhost:3000/api"
SCHEMA = json.loads((Path(__file__).parents[1] / "contracts" / "events.schema.json").read_text())
CHAVE_SQUAD = {"X-API-Key": "dev-track"}
CHAVE_SENSOR = {"X-Device-Key": "troque-esta-chave"}
GUEST = {"Authorization": "Basic " + base64.b64encode(b"guest:guest").decode()}
CARGA = f"CRG-E2E-{uuid.uuid4().hex[:6]}"
DEVICE = f"IOT-E2E-{uuid.uuid4().hex[:6]}"

falhas = 0


def http(metodo, url, corpo=None, headers=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, dados, {"Content-Type": "application/json", **(headers or {})}, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            texto = r.read().decode()
            return r.status, json.loads(texto) if texto else None
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def ok(condicao, descricao):
    global falhas
    print(("  ✅ " if condicao else "  ❌ ") + descricao)
    falhas += not condicao


def esperar(descricao, funcao, segundos=60):
    fim = time.time() + segundos
    while time.time() < fim:
        try:
            if funcao():
                return True
        except (urllib.error.URLError, ConnectionError, OSError, KeyError, IndexError, TypeError):
            pass
        time.sleep(1)
    print(f"  ❌ timeout esperando {descricao}")
    return False


def ler_fila(fila, quantidade=50):
    """Le as mensagens da fila (consome com ack, para o teste poder rodar de novo)."""
    _, msgs = http(
        "POST",
        f"{RABBIT}/queues/%2F/{fila}/get",
        {"count": quantidade, "ackmode": "ack_requeue_false", "encoding": "auto"},
        GUEST,
    )
    return [json.loads(m["payload"]) for m in msgs]


def publicar(routing_key, payload):
    corpo = {
        "properties": {"content_type": "application/json", "delivery_mode": 2},
        "routing_key": routing_key,
        "payload": payload,
        "payload_encoding": "string",
    }
    return http("POST", f"{RABBIT}/exchanges/%2F/siglog.events/publish", corpo, GUEST)[1]


def evento(event_type, producer, payload):
    return json.dumps(
        {
            "eventType": event_type,
            "version": "1.0",
            "eventId": str(uuid.uuid4()),
            "occurredAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "producer": producer,
            "payload": payload,
        }
    )


def status_da_carga():
    return (http("GET", f"{TRACK}/shipments/{CARGA}", headers=CHAVE_SQUAD)[1] or {}).get("status")


def contar_dlq():
    return http("GET", f"{RABBIT}/queues/%2F/track.eventos.dlq", headers=GUEST)[1].get("messages", 0)


def main():
    print("1) Servicos no ar")
    ok(esperar("Track", lambda: http("GET", f"{TRACK}/health")[0] == 200), "Track responde /health")
    ok(esperar("RabbitMQ", lambda: http("GET", f"{RABBIT}/overview", headers=GUEST)[0] == 200), "RabbitMQ no ar")
    ok(
        esperar("fila do Track", lambda: http("GET", f"{RABBIT}/queues/%2F/track.eventos", headers=GUEST)[0] == 200),
        "Track declarou a fila track.eventos",
    )
    _, filas = http("GET", f"{RABBIT}/queues/%2F", headers=GUEST)
    ok("track.eventos.dlq" in {q["name"] for q in filas}, "DLQ track.eventos.dlq existe")
    _, binds = http("GET", f"{RABBIT}/queues/%2F/track.eventos/bindings", headers=GUEST)
    chaves = {b["routing_key"] for b in binds if b["source"] == "siglog.events"}
    esperadas = {"wms.carga_recebida_no_cd", "wms.carga_expedida", "fleet.viagem_iniciada", "people.motorista_escalado"}
    ok(chaves == esperadas, f"bindings de track.eventos: {sorted(chaves)}")
    for f in ("demo.fleet", "demo.finance", "demo.customer"):
        ler_fila(f, 500)  # limpa sobras de execucoes anteriores

    print("2) WMS -> Track (CargaExpedida)")
    expedida = {
        "cargaId": CARGA,
        "pedidoId": "PED-E2E",
        "cdId": "CD-REC",
        "docaExpedicao": "D7",
        "manifestoId": "MAN-E2E",
        "volumes": 4,
    }
    roteado = publicar("wms.carga_expedida", evento("CargaExpedida", "siglog-wms", expedida)).get("routed")
    ok(roteado, "CargaExpedida roteado para track.eventos")
    ok(esperar("EXPEDIDA", lambda: status_da_carga() == "EXPEDIDA", 15), f"GET /shipments/{CARGA} -> EXPEDIDA")

    print("3) Sensor vinculado a carga")
    vinculo = {"deviceId": DEVICE, "shipmentId": CARGA, "tipoCarga": "VACINA"}
    ok(http("POST", f"{TRACK}/devices", vinculo, CHAVE_SQUAD)[0] == 201, "POST /devices")

    print("4) People + Fleet -> Track (MotoristaEscalado, ViagemIniciada)")
    escala = {"escalaId": "ESC-E2E", "motoristaId": "MOT-E2E", "viagemId": "VGM-E2E"}
    publicar("people.motorista_escalado", evento("MotoristaEscalado", "siglog-people", escala))
    viagem = {
        "viagemId": "VGM-E2E",
        "rotaId": "ROT-E2E",
        "veiculoId": "VEI-E2E",
        "cargas": [CARGA],
        "previsaoChegadaAt": "2026-12-01T10:00:00Z",
    }
    publicar("fleet.viagem_iniciada", evento("ViagemIniciada", "siglog-fleet", viagem))
    ok(esperar("EM_TRANSITO", lambda: status_da_carga() == "EM_TRANSITO", 15), "carga EM_TRANSITO")
    carga = http("GET", f"{TRACK}/shipments/{CARGA}", headers=CHAVE_SQUAD)[1]
    ok(
        (carga["viagemId"], carga["veiculoId"], carga["motoristaId"]) == ("VGM-E2E", "VEI-E2E", "MOT-E2E"),
        "carga com viagem e veiculo (Fleet) e motorista (People)",
    )

    print("5) Sensor -> Track -> filas dos outros squads")
    for temp in (9.0, 9.5, 10.5, 5.0):  # 3 fora da faixa (alerta) e 1 normal (encerra)
        leitura = {
            "deviceId": DEVICE,
            "temperatura": temp,
            "umidade": 60,
            "bateria": 90,
            "latitude": -8.05,
            "longitude": -34.9,
        }
        ok(http("POST", f"{TRACK}/sensor-readings", leitura, CHAVE_SENSOR)[0] == 202, f"leitura {temp} °C aceita")
    sinistro = {"cargaId": CARGA, "tipoSinistro": "AVARIA", "descricao": "Porta do bau aberta (teste E2E)"}
    status, corpo = http("POST", f"{TRACK}/incidents", sinistro, CHAVE_SQUAD)
    ok(status == 201 and corpo["viagemId"] == "VGM-E2E", "sinistro registrado (POST /incidents) com a viagem")
    time.sleep(2)

    esperado = {
        "demo.fleet": {"PosicaoAtualizada": 4, "SensorTemperaturaAlerta": 1, "SinistroRegistrado": 1},
        "demo.finance": {"SensorAlertaEncerrado": 1, "SinistroRegistrado": 1},
        "demo.customer": {
            "PosicaoAtualizada": 4,
            "SensorTemperaturaAlerta": 1,
            "SensorAlertaEncerrado": 1,
            "SinistroRegistrado": 1,
        },
    }
    for fila, contagem in esperado.items():
        msgs = [m for m in ler_fila(fila) if m.get("payload", {}).get("cargaId") == CARGA]
        recebidos = {}
        for m in msgs:
            recebidos[m["eventType"]] = recebidos.get(m["eventType"], 0) + 1
        ok(recebidos == contagem, f"{fila}: {recebidos}")
        try:
            for m in msgs:
                jsonschema.validate(m, SCHEMA)
            ok(bool(msgs), f"{fila}: envelope corporativo e events.schema.json")
        except jsonschema.ValidationError as erro:
            ok(False, f"{fila}: mensagem fora do schema: {erro.message}")
        if fila == "demo.fleet":
            alerta = next((m["payload"] for m in msgs if m["eventType"] == "SensorTemperaturaAlerta"), {})
            ok(
                alerta.get("viagemId") == "VGM-E2E" and alerta.get("severidade") == "ALTA",
                "SensorTemperaturaAlerta com a viagem do Fleet e severidade ALTA",
            )
    _, alertas = http("GET", f"{TRACK}/alerts?shipmentId={CARGA}", headers=CHAVE_SQUAD)
    ok(len(alertas) == 1 and alertas[0]["status"] == "ENCERRADO", "alerta registrado e encerrado em /alerts")

    print("6) Mensagem fora do contrato vai para a DLQ")
    antes = contar_dlq()
    publicar("wms.carga_expedida", "isto nao e json")
    publicar("wms.carga_expedida", json.dumps({"event": "CargaExpedida", "shipmentId": CARGA}))  # sem envelope
    ok(esperar("DLQ", lambda: contar_dlq() >= antes + 2, 20), "track.eventos.dlq recebeu as 2 mensagens invalidas")

    print("7) Observabilidade")
    up = f"{PROMETHEUS}/query?query=up%7Bjob%3D%22siglog-track%22%7D"
    ok(
        esperar("Prometheus", lambda: http("GET", up)[1]["data"]["result"][0]["value"][1] == "1", 30),
        "Prometheus coleta o Track (up=1)",
    )
    consumidos = f"{PROMETHEUS}/query?query=track_eventos_consumidos_total"
    ok(
        esperar("metrica", lambda: http("GET", consumidos)[1]["data"]["result"], 30),
        "metrica track_eventos_consumidos_total chegou no Prometheus",
    )
    ok(
        esperar("Grafana", lambda: http("GET", f"{GRAFANA}/dashboards/uid/siglog-track")[0] == 200, 30),
        "dashboard 'SIG-Log Track — Telemetria' carregado no Grafana",
    )

    print(f"\n{'TUDO OK' if not falhas else f'{falhas} FALHA(S)'}")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
