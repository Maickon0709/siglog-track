"""Padrao corporativo de mensageria (corporate/event_catalog.md) e ACL do Track."""

from unittest.mock import MagicMock

import pytest

from src.domain.carga import EventoInvalido
from src.infrastructure.acl_corporativa import ids_das_cargas, ler_envelope, para_corporativo
from src.infrastructure.consumidor import declarar_topologia, tratar_mensagem
from src.infrastructure.publicador import envelope, routing_key

VINCULO = {"deviceId": "IOT-1", "shipmentId": "CRG-1", "vehicleId": "VEI-1", "tripId": "VGM-1"}
ALERTA = {
    **VINCULO,
    "alertId": "ALT-1",
    "tipo": "TEMPERATURA_ALTA",
    "valor": 9.4,
    "limiteMin": 2.0,
    "limiteMax": 8.0,
    "tipoCarga": "VACINA",
    "severidade": "CRITICA",
    "inicioViolacao": "2026-10-15T18:44:52Z",
    "latitude": -8.0,
    "longitude": -34.9,
}


@pytest.mark.parametrize(
    "evento,chave",
    [
        ("SensorTemperaturaAlerta", "track.sensor_temperatura_alerta"),
        ("SinistroRegistrado", "track.sinistro_registrado"),
        ("PosicaoAtualizada", "track.posicao_atualizada"),
        ("DispositivoOffline", "track.dispositivo_offline"),
    ],
)
def test_routing_key(evento, chave):
    assert routing_key("track", evento) == chave


def test_routing_key_igual_ao_catalogo():
    assert routing_key("wms", "CargaRecebidaNoCD") == "wms.carga_recebida_no_cd"
    assert routing_key("people", "MotoristaEscalado") == "people.motorista_escalado"
    assert routing_key("finance", "CTeEmitido") == "finance.cte_emitido"


def test_envelope_corporativo():
    msg = envelope("DispositivoOffline", {"cargaId": "CRG-1"}, "siglog-track")
    assert set(msg) == {"eventType", "version", "eventId", "occurredAt", "producer", "payload"}
    assert msg["version"] == "1.0" and msg["producer"] == "siglog-track"
    assert msg["occurredAt"].endswith("Z") and "." not in msg["occurredAt"]


def test_acl_alerta_vira_sensor_temperatura_alerta():
    nome, p = para_corporativo("AlertaTemperatura", ALERTA)
    assert nome == "SensorTemperaturaAlerta"
    assert p["dispositivoId"] == "IOT-1" and p["cargaId"] == "CRG-1" and p["viagemId"] == "VGM-1"
    assert (p["temperaturaAtualC"], p["limiteMinC"], p["limiteMaxC"]) == (9.4, 2.0, 8.0)
    assert p["severidade"] == "ALTA" and p["latitude"] == -8.0


def test_acl_alerta_de_umidade_tem_evento_proprio():
    nome, p = para_corporativo(
        "AlertaTemperatura",
        {**ALERTA, "tipo": "UMIDADE_ALTA", "valor": 95.0, "limiteMin": None, "limiteMax": 90.0, "severidade": "ALERTA"},
    )
    assert nome == "SensorUmidadeAlerta"
    assert (p["umidadeAtualPct"], p["limiteMaxPct"], p["severidade"]) == (95.0, 90.0, "MEDIA")


def test_acl_renomeia_campos_dos_demais_eventos():
    nome, p = para_corporativo("AlertaTemperaturaEncerrado", {**VINCULO, "alertId": "ALT-1"})
    assert nome == "SensorAlertaEncerrado"
    assert p == {
        "dispositivoId": "IOT-1",
        "cargaId": "CRG-1",
        "veiculoId": "VEI-1",
        "viagemId": "VGM-1",
        "alertaId": "ALT-1",
    }


def test_ler_envelope_exige_as_6_chaves():
    with pytest.raises(EventoInvalido, match="occurredAt"):
        ler_envelope({"eventType": "X", "version": "1.0", "eventId": "1", "producer": "p", "payload": {}})


def test_ids_das_cargas_aceita_texto_ou_objeto():
    assert ids_das_cargas(["CRG-1", {"cargaId": "CRG-2"}, {"outro": 1}, None]) == ["CRG-1", "CRG-2"]


def test_topologia_declara_fila_dlq_e_bindings():
    canal = MagicMock()
    declarar_topologia(
        canal, "siglog.events", "siglog.events.dlx", "track.eventos", ["wms.carga_expedida", "fleet.viagem_iniciada"]
    )
    binds = {(c.args[0], c.args[1], c.kwargs["routing_key"]) for c in canal.queue_bind.call_args_list}
    assert binds == {
        ("track.eventos.dlq", "siglog.events.dlx", "track.eventos"),
        ("track.eventos", "siglog.events", "wms.carga_expedida"),
        ("track.eventos", "siglog.events", "fleet.viagem_iniciada"),
    }
    fila = [c for c in canal.queue_declare.call_args_list if c.args[0] == "track.eventos"][0]
    assert fila.kwargs["arguments"]["x-dead-letter-exchange"] == "siglog.events.dlx"


def test_mensagem_quebrada_vai_para_dlq():
    assert tratar_mensagem(b"nao e json", lambda m: True) is False
    assert tratar_mensagem(b"[1, 2]", lambda m: True) is False


def test_erro_no_processamento_vai_para_dlq():
    def explode(_):
        raise RuntimeError("falhou")

    assert tratar_mensagem(b'{"eventType": "X"}', explode) is False


def test_mensagem_ok_recebe_ack():
    assert tratar_mensagem(b'{"eventType": "X"}', lambda m: False) is True
