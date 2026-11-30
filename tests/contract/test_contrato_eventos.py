"""Contrato: toda mensagem publicada segue o envelope corporativo e contracts/events.schema.json."""

import json
import re
from pathlib import Path

import jsonschema
import pytest

RAIZ = Path(__file__).parents[2]
SCHEMA = json.loads((RAIZ / "contracts" / "events.schema.json").read_text())
CHAVES = {"eventType", "version", "eventId", "occurredAt", "producer", "payload"}


def test_eventos_publicados_respeitam_schema(ctx, enviar):
    client, pub = ctx
    for t in (9.0, 9.5, 10.5, 5.0):
        enviar(client, t, umidade=60, bateria=80, latitude=-8.05, longitude=-34.9)
    client.post(
        "/incidents",
        json={
            "cargaId": "EXP-001",
            "tipoSinistro": "ROUBO",
            "descricao": "Carga roubada na BR-232",
            "boletimOcorrencia": "BO-123",
        },
    )
    assert {m["eventType"] for m in pub.mensagens} >= {
        "TemperaturaAtualizada",
        "PosicaoAtualizada",
        "SensorTemperaturaAlerta",
        "SensorAlertaEncerrado",
        "SinistroRegistrado",
    }
    for msg in pub.mensagens:
        assert set(msg) == CHAVES
        jsonschema.validate(msg, SCHEMA)
        assert msg["payload"]["cargaId"] == "EXP-001"
    assert "track.sensor_temperatura_alerta" in pub.routing_keys
    assert "track.sinistro_registrado" in pub.routing_keys


def test_contrato_offline(ctx, enviar):
    client, pub = ctx
    enviar(client, 5.0)
    servico = client.app.state.servico
    servico.offline_segundos = -1
    servico.verificar_offline()
    assert pub.mensagens[-1]["eventType"] == "DispositivoOffline"
    jsonschema.validate(pub.mensagens[-1], SCHEMA)


def test_exemplos_em_docs_seguem_o_schema():
    exemplos = sorted((RAIZ / "docs" / "events").glob("*.json"))
    assert {p.stem for p in exemplos} == set(SCHEMA["$defs"])
    for arq in exemplos:
        jsonschema.validate(json.loads(arq.read_text()), SCHEMA)


def test_blocos_json_do_06_events_tem_o_envelope():
    """Mesma regra do workflow ci-docs-and-contracts.yml da plataforma."""
    texto = (RAIZ / "docs" / "06_events.md").read_text()
    blocos = re.findall(r"```json\s*\n(.*?)\n```", texto, re.DOTALL)
    assert blocos
    for bloco in blocos:
        msg = json.loads(bloco)
        if set(msg) & {"eventType", "eventId", "occurredAt", "producer"}:
            assert CHAVES <= set(msg)


def test_schema_rejeita_payload_quebrado():
    msg = {
        "eventType": "SensorTemperaturaAlerta",
        "eventId": "x",
        "version": "1.0",
        "producer": "siglog-track",
        "occurredAt": "2026-11-26T14:00:00Z",
        "payload": {"dispositivoId": "IOT-001"},
    }
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(msg, SCHEMA)


def test_openapi_publicado_esta_atualizado():
    """O docs/openapi.yaml precisa bater com a API real (rode scripts/exportar_openapi.py)."""
    yaml = pytest.importorskip("yaml")
    from src.api.main import criar_app

    publicado = yaml.safe_load((RAIZ / "docs" / "openapi.yaml").read_text())
    assert publicado["openapi"].startswith("3.0")
    assert publicado == json.loads(json.dumps(criar_app(iniciar_monitor=False).openapi()))
