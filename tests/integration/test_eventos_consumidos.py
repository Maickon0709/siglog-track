"""UC09: o Track consome CargaRecebidaNoCD, CargaExpedida (WMS), ViagemIniciada (Fleet)
e MotoristaEscalado (People) no envelope corporativo."""

import pytest

from src.domain.carga import EventoInvalido


def evento(event_type, producer, payload, event_id):
    return {
        "eventType": event_type,
        "version": "1.0",
        "eventId": event_id,
        "occurredAt": "2026-10-15T14:30:00Z",
        "producer": producer,
        "payload": payload,
    }


RECEBIDA = evento(
    "CargaRecebidaNoCD",
    "siglog-wms",
    {
        "cargaId": "EXP-001",
        "pedidoId": "PED-1",
        "cdId": "CD-REC",
        "docaRecebimento": "D1",
        "pesoKg": 240.5,
        "cubagemM3": 1.2,
        "lote": "L-9",
    },
    "e-1",
)
EXPEDIDA = evento(
    "CargaExpedida",
    "siglog-wms",
    {
        "cargaId": "EXP-001",
        "pedidoId": "PED-1",
        "cdId": "CD-REC",
        "docaExpedicao": "D7",
        "manifestoId": "MAN-77",
        "volumes": 12,
    },
    "e-2",
)
VIAGEM = evento(
    "ViagemIniciada",
    "siglog-fleet",
    {
        "viagemId": "VGM-9",
        "rotaId": "ROT-1",
        "veiculoId": "VEI-777",
        "motoristaId": None,
        "cargas": ["EXP-001", {"cargaId": "EXP-002"}],
        "previsaoChegadaAt": "2026-10-16T10:00:00Z",
    },
    "e-3",
)
MOTORISTA = evento(
    "MotoristaEscalado",
    "siglog-people",
    {
        "escalaId": "ESC-1",
        "motoristaId": "MOT-5",
        "viagemId": "VGM-9",
        "inicioJornadaAt": "2026-10-15T13:00:00Z",
        "fimPrevistoAt": "2026-10-15T21:00:00Z",
        "cnhCategoria": "E",
    },
    "e-4",
)


def test_ciclo_completo_da_carga(ctx):
    client, pub = ctx
    servico = client.app.state.servico
    assert client.get("/shipments/EXP-001").status_code == 404

    assert servico.processar_evento_externo(RECEBIDA) is True
    assert client.get("/shipments/EXP-001").json()["status"] == "RECEBIDA_NO_CD"

    assert servico.processar_evento_externo(EXPEDIDA) is True
    carga = client.get("/shipments/EXP-001").json()
    assert carga["status"] == "EXPEDIDA" and carga["manifestoId"] == "MAN-77" and carga["volumes"] == 12

    assert servico.processar_evento_externo(MOTORISTA) is True  # chega antes da viagem
    assert servico.processar_evento_externo(VIAGEM) is True
    carga = client.get("/shipments/EXP-001").json()
    assert carga["status"] == "EM_TRANSITO"
    assert (carga["viagemId"], carga["veiculoId"], carga["motoristaId"]) == ("VGM-9", "VEI-777", "MOT-5")
    assert client.get("/shipments/EXP-002").json()["status"] == "EM_TRANSITO"

    # o sensor vinculado a carga passa a publicar com a viagem e o veiculo do Fleet
    disp = client.get("/devices/IOT-001").json()
    assert (disp["tripId"], disp["vehicleId"]) == ("VGM-9", "VEI-777")


def test_status_nao_volta_com_evento_atrasado(ctx):
    client, _ = ctx
    servico = client.app.state.servico
    servico.processar_evento_externo(VIAGEM)
    servico.processar_evento_externo(EXPEDIDA)
    servico.processar_evento_externo(RECEBIDA)
    carga = client.get("/shipments/EXP-001").json()
    assert carga["status"] == "EM_TRANSITO" and carga["manifestoId"] == "MAN-77"


def test_motorista_escalado_depois_da_viagem(ctx):
    client, _ = ctx
    servico = client.app.state.servico
    servico.processar_evento_externo(VIAGEM)
    servico.processar_evento_externo(MOTORISTA)
    assert client.get("/shipments/EXP-002").json()["motoristaId"] == "MOT-5"


def test_evento_repetido_e_ignorado(ctx):
    servico = ctx[0].app.state.servico
    assert servico.processar_evento_externo(EXPEDIDA) is True
    assert servico.processar_evento_externo(EXPEDIDA) is False


def test_evento_que_nao_interessa_e_ignorado(ctx):
    msg = evento("PedidoCriado", "siglog-customer", {"pedidoId": "PED-1"}, "e-9")
    assert ctx[0].app.state.servico.processar_evento_externo(msg) is False


@pytest.mark.parametrize(
    "msg",
    [
        {"eventType": "CargaExpedida", "eventId": "x", "payload": {"cargaId": "EXP-001"}},  # envelope incompleto
        {**EXPEDIDA, "payload": "texto"},
        {**EXPEDIDA, "eventId": "e-10", "payload": {"pedidoId": "PED-1"}},  # sem cargaId
        {**VIAGEM, "eventId": "e-11", "payload": {"viagemId": "VGM-1"}},  # sem cargas
    ],
)
def test_evento_invalido_vai_para_dlq(ctx, msg):
    with pytest.raises(EventoInvalido):
        ctx[0].app.state.servico.processar_evento_externo(msg)


def test_status_exige_chave_de_squad(ctx):
    client, _ = ctx
    assert client.get("/shipments/EXP-001", headers={"X-API-Key": ""}).status_code == 401
