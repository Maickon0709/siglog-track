"""UC11: rastreamento em tempo real pelo GPS do celular, geofencing do destino e painel ao vivo."""

import json
from pathlib import Path

import jsonschema

from tests.conftest import CHAVE
from tests.integration.test_eventos_consumidos import EXPEDIDA, RECEBIDA, VIAGEM

SCHEMA = json.loads((Path(__file__).parents[2] / "contracts" / "events.schema.json").read_text())
PERTO_DO_DESTINO = {"latitude": -8.0482, "longitude": -34.8902}
LONGE = {"latitude": -8.0631, "longitude": -34.8711}


def posicao(client, carga="EXP-001", **coords):
    corpo = {"cargaId": carga, "rastreadorId": "CEL-1", "precisaoMetros": 8, "velocidadeKmh": 42, **(coords or LONGE)}
    return client.post("/positions", headers=CHAVE, json=corpo)


def test_posicao_exige_a_chave_do_rastreador(ctx):
    client, _ = ctx
    r = client.post("/positions", headers={"X-Device-Key": "errada"}, json={"cargaId": "EXP-001", **LONGE})
    assert r.status_code == 401


def test_posicao_de_carga_desconhecida_responde_404(ctx):
    client, _ = ctx
    assert posicao(client, carga="NAO-EXISTE").status_code == 404


def test_posicao_publica_posicao_atualizada_e_vira_a_localizacao_da_carga(ctx):
    client, pub = ctx
    r = posicao(client)
    assert r.status_code == 202
    assert r.json()["eventos"] == ["PosicaoAtualizada"]
    msg = pub.mensagens[-1]
    jsonschema.validate(msg, SCHEMA)
    assert msg["payload"] == {
        "cargaId": "EXP-001",
        "viagemId": "VIA-1",
        "veiculoId": "VEI-042",
        "dispositivoId": "CEL-1",
        **LONGE,
    }
    loc = client.get("/shipments/EXP-001/location").json()
    assert loc["fonte"] == "RASTREADOR" and loc["latitude"] == LONGE["latitude"] and loc["velocidadeKmh"] == 42


def test_alerta_do_sensor_sai_com_a_posicao_do_celular(ctx, enviar):
    client, pub = ctx
    posicao(client)
    for t in (9.0, 9.5, 10.5):
        enviar(client, t, latitude=-1.0, longitude=-1.0)  # posicao fixa do firmware, ignorada
    alerta = next(m for m in pub.mensagens if m["eventType"] == "SensorTemperaturaAlerta")
    assert (alerta["payload"]["latitude"], alerta["payload"]["longitude"]) == (LONGE["latitude"], LONGE["longitude"])
    sinistro = client.post("/incidents", json={"cargaId": "EXP-001", "tipoSinistro": "AVARIA", "descricao": "Porta"})
    assert sinistro.json()["latitude"] == LONGE["latitude"]


def test_destino_so_wms_fleet_ou_track(ctx):
    client, _ = ctx
    corpo = {**PERTO_DO_DESTINO, "raioMetros": 200, "nome": "Hospital"}
    negado = client.put("/shipments/EXP-001/destination", json=corpo, headers={"X-API-Key": "dev-finance"})
    assert negado.status_code == 403
    r = client.put("/shipments/EXP-001/destination", json=corpo)
    assert r.status_code == 200
    assert r.json()["nome"] == "Hospital" and r.json()["chegouEm"] is None
    assert client.put("/shipments/NADA/destination", json=corpo).status_code == 404


def test_chegada_ao_destino_publica_evento_uma_vez(ctx):
    client, pub = ctx
    client.put("/shipments/EXP-001/destination", json={**PERTO_DO_DESTINO, "nome": "Hospital"})
    assert posicao(client).json()["chegouAoDestino"] is False
    r = posicao(client, **PERTO_DO_DESTINO).json()
    assert r["eventos"] == ["PosicaoAtualizada", "CargaChegouAoDestino"] and r["distanciaDestinoMetros"] == 0
    posicao(client, **PERTO_DO_DESTINO)
    chegadas = [m for m in pub.mensagens if m["eventType"] == "CargaChegouAoDestino"]
    assert len(chegadas) == 1
    jsonschema.validate(chegadas[0], SCHEMA)
    assert pub.routing_keys[-2] == "track.carga_chegou_ao_destino"


def test_painel_ao_vivo_junta_pedido_posicao_temperatura_e_destino(ctx, enviar):
    client, _ = ctx
    servico = client.app.state.servico
    for msg in (RECEBIDA, EXPEDIDA, VIAGEM):
        servico.processar_evento_externo(msg)
    client.put("/shipments/EXP-001/destination", json={**PERTO_DO_DESTINO, "nome": "Hospital"})
    posicao(client)
    enviar(client, 5.0)
    posicao(client, **PERTO_DO_DESTINO)

    painel = client.get("/tracking/live/PED-1", headers={"X-API-Key": "dev-customer"}).json()
    assert painel["pedidoId"] == "PED-1" and painel["status"] == "OUT_FOR_DELIVERY"
    c = painel["cargas"][0]
    assert c["carga"]["status"] == "EM_TRANSITO"
    assert c["sensor"]["temperatura"] == 5.0 and c["sensor"]["faixa"] == {"tempMin": 2.0, "tempMax": 8.0}
    assert c["trajeto"] == [[LONGE["latitude"], LONGE["longitude"]], [-8.0482, -34.8902]]
    assert c["destino"]["chegouEm"] is not None
    assert any(e["description"] == "Chegou ao Hospital" for e in painel["events"])
    rastreio = client.get("/tracking/orders/PED-1", headers={"X-API-Key": "dev-customer"}).json()
    assert rastreio["status"] == "OUT_FOR_DELIVERY"


def test_painel_aceita_carga_sem_pedido_e_404_para_desconhecido(ctx):
    client, _ = ctx
    painel = client.get("/tracking/live/EXP-001").json()
    assert painel["pedidoId"] is None and painel["cargas"][0]["carga"]["status"] == "AGUARDANDO"
    assert client.get("/tracking/live/NADA").status_code == 404
    assert client.get("/tracking/live/EXP-001", headers={"X-API-Key": "x"}).status_code == 401


def test_paginas_do_motorista_e_de_acompanhamento(ctx):
    client, _ = ctx
    assert "watchPosition" in client.get("/motorista").text
    assert "/tracking/live/" in client.get("/acompanhar/PED-1").text
    assert client.get("/", follow_redirects=False).headers["location"] == "/acompanhar"
