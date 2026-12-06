"""Gera o contrato dos eventos publicados pelo Track:

- contracts/events.schema.json  JSON Schema (draft 2020-12) com o envelope corporativo
- docs/events/<Evento>.json     um exemplo valido por evento (validados pelo CI da plataforma)

Rode depois de mudar qualquer payload:
    python -m scripts.gerar_contrato_eventos
"""

import json
from pathlib import Path

RAIZ = Path(__file__).parents[1]

S = {"type": "string"}
S_NULL = {"type": ["string", "null"]}
N = {"type": "number"}
N_NULL = {"type": ["number", "null"]}
INT = {"type": "integer"}
INT_NULL = {"type": ["integer", "null"]}
DATA = {"type": "string", "format": "date-time"}
LAT = {"type": ["number", "null"], "minimum": -90, "maximum": 90}
LON = {"type": ["number", "null"], "minimum": -180, "maximum": 180}
SEVERIDADE = {"type": "string", "enum": ["MEDIA", "ALTA"]}
TIPO_VIOLACAO = {"type": "string", "enum": ["TEMPERATURA_ALTA", "TEMPERATURA_BAIXA", "UMIDADE_ALTA"]}
VINCULO = {"dispositivoId": S, "cargaId": S, "veiculoId": S_NULL, "viagemId": S_NULL}

PAYLOADS = {
    # Eventos do catalogo corporativo
    "SensorTemperaturaAlerta": {
        **VINCULO,
        "temperaturaAtualC": N,
        "limiteMinC": N_NULL,
        "limiteMaxC": N_NULL,
        "latitude": LAT,
        "longitude": LON,
        "severidade": SEVERIDADE,
        "tipo": {"type": "string", "enum": ["TEMPERATURA_ALTA", "TEMPERATURA_BAIXA"]},
        "alertaId": S,
        "tipoCarga": S,
        "inicioViolacao": DATA,
    },
    "SinistroRegistrado": {
        "sinistroId": S,
        "viagemId": S_NULL,
        "cargaId": S,
        "tipoSinistro": {"type": "string", "enum": ["ACIDENTE", "AVARIA", "EXTRAVIO", "OUTRO", "ROUBO"]},
        "latitude": LAT,
        "longitude": LON,
        "descricao": S,
        "boletimOcorrencia": S_NULL,
        "registradoEm": DATA,
    },
    # Extensoes do Track (mesmo envelope, fora do catalogo dos 10 eventos)
    "SensorUmidadeAlerta": {
        **VINCULO,
        "umidadeAtualPct": N,
        "limiteMaxPct": N,
        "latitude": LAT,
        "longitude": LON,
        "severidade": SEVERIDADE,
        "alertaId": S,
        "tipoCarga": S,
        "inicioViolacao": DATA,
    },
    "SensorAlertaEncerrado": {
        "alertaId": S,
        **VINCULO,
        "tipo": TIPO_VIOLACAO,
        "valorExtremo": N,
        "inicioViolacao": DATA,
        "fimViolacao": DATA,
        "duracaoSegundos": INT,
    },
    "PosicaoAtualizada": {**VINCULO, "latitude": N, "longitude": N},
    "TemperaturaAtualizada": {
        **VINCULO,
        "temperatura": N,
        "umidade": N_NULL,
        "bateria": INT_NULL,
        "dentroDaFaixa": {"type": "boolean"},
    },
    "DispositivoOffline": {**VINCULO, "ultimaLeitura": DATA, "segundosSemSinal": INT},
    "CargaChegouAoDestino": {
        **VINCULO,
        "destino": S_NULL,
        "latitude": N,
        "longitude": N,
        "distanciaMetros": N,
        "raioMetros": N,
        "chegadaEm": DATA,
    },
}

V = {"dispositivoId": "IOT-TEMP-402", "cargaId": "CRG-2026-0311", "veiculoId": "VEI-042", "viagemId": "VGM-2026-0088"}
EXEMPLOS = {
    "SensorTemperaturaAlerta": {
        "dispositivoId": "IOT-TEMP-402",
        "viagemId": "VGM-2026-0088",
        "cargaId": "CRG-2026-0311",
        "temperaturaAtualC": 9.4,
        "limiteMinC": 2.0,
        "limiteMaxC": 8.0,
        "latitude": -8.0476,
        "longitude": -34.877,
        "severidade": "MEDIA",
        "tipo": "TEMPERATURA_ALTA",
        "alertaId": "ALT-3f2b8c",
        "veiculoId": "VEI-042",
        "tipoCarga": "VACINA",
        "inicioViolacao": "2026-10-15T18:44:52Z",
    },
    "SinistroRegistrado": {
        "sinistroId": "SIN-7A1C90D2",
        "viagemId": "VGM-2026-0088",
        "cargaId": "CRG-2026-0311",
        "tipoSinistro": "AVARIA",
        "latitude": -8.0476,
        "longitude": -34.877,
        "descricao": "Porta do bau aberta durante a viagem",
        "boletimOcorrencia": None,
        "registradoEm": "2026-10-15T19:02:10Z",
    },
    "SensorUmidadeAlerta": {
        "dispositivoId": "IOT-TEMP-402",
        "viagemId": "VGM-2026-0088",
        "cargaId": "CRG-2026-0311",
        "umidadeAtualPct": 95.0,
        "limiteMaxPct": 90.0,
        "latitude": -8.0476,
        "longitude": -34.877,
        "severidade": "MEDIA",
        "alertaId": "ALT-9c41aa",
        "veiculoId": "VEI-042",
        "tipoCarga": "RESFRIADO",
        "inicioViolacao": "2026-10-15T18:44:52Z",
    },
    "SensorAlertaEncerrado": {
        "alertaId": "ALT-3f2b8c",
        **V,
        "tipo": "TEMPERATURA_ALTA",
        "valorExtremo": 10.5,
        "inicioViolacao": "2026-10-15T18:44:52Z",
        "fimViolacao": "2026-10-15T18:52:12Z",
        "duracaoSegundos": 440,
    },
    "PosicaoAtualizada": {**V, "latitude": -8.0476, "longitude": -34.877},
    "TemperaturaAtualizada": {**V, "temperatura": 5.2, "umidade": 61.0, "bateria": 88, "dentroDaFaixa": True},
    "DispositivoOffline": {**V, "ultimaLeitura": "2026-10-15T18:40:00Z", "segundosSemSinal": 75},
    "CargaChegouAoDestino": {
        **V,
        "dispositivoId": "CEL-MOTORISTA",
        "destino": "Hospital da Restauracao",
        "latitude": -8.0631,
        "longitude": -34.8711,
        "distanciaMetros": 142.7,
        "raioMetros": 200.0,
        "chegadaEm": "2026-10-16T08:51:30Z",
    },
}


def schema() -> dict:
    defs = {}
    for nome, campos in PAYLOADS.items():
        defs[nome] = {
            "type": "object",
            "required": ["eventType", "version", "eventId", "occurredAt", "producer", "payload"],
            "properties": {
                "eventType": {"type": "string", "const": nome},
                "version": {"type": "string", "const": "1.0"},
                "eventId": {"type": "string", "format": "uuid"},
                "occurredAt": DATA,
                "producer": {"type": "string", "const": "siglog-track"},
                "payload": {
                    "type": "object",
                    "required": list(campos),
                    "properties": campos,
                    "additionalProperties": False,
                },
            },
            "additionalProperties": False,
        }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://siglog.local/squads/siglog-track/contracts/events.schema.json",
        "title": "Eventos publicados pelo siglog-track (exchange siglog.events, envelope corporativo)",
        "oneOf": [{"$ref": f"#/$defs/{nome}"} for nome in PAYLOADS],
        "$defs": defs,
    }


def exemplo(nome: str, i: int) -> dict:
    return {
        "eventType": nome,
        "version": "1.0",
        "eventId": f"9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dc{i:03d}",
        "occurredAt": "2026-10-15T18:45:12Z",
        "producer": "siglog-track",
        "payload": EXEMPLOS[nome],
    }


def main() -> None:
    destino = RAIZ / "contracts" / "events.schema.json"
    destino.write_text(json.dumps(schema(), indent=2, ensure_ascii=False) + "\n")
    pasta = RAIZ / "docs" / "events"
    pasta.mkdir(parents=True, exist_ok=True)
    for i, nome in enumerate(PAYLOADS):
        (pasta / f"{nome}.json").write_text(json.dumps(exemplo(nome, i), indent=2, ensure_ascii=False) + "\n")
    print(f"Schema em {destino} e {len(PAYLOADS)} exemplos em {pasta}")


if __name__ == "__main__":
    main()
