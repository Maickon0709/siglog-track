"""Anti-Corruption Layer entre o dominio do Track e a linguagem publicada da plataforma
(corporate/event_catalog.md).

- Saida: eventos internos (deviceId, shipmentId, ...) viram eventos corporativos
  (dispositivoId, cargaId, ...). AlertaTemperatura vira SensorTemperaturaAlerta.
- Entrada: valida o envelope corporativo antes de qualquer regra de dominio. Eventos no formato
  atual do WMS (`event`, `timestamp`, campos soltos) sao traduzidos para o envelope corporativo.
"""

from __future__ import annotations

from src.domain.carga import EventoInvalido

CHAVES_ENVELOPE = ("eventType", "version", "eventId", "occurredAt", "producer", "payload")

_CAMPOS = {
    "deviceId": "dispositivoId",
    "shipmentId": "cargaId",
    "tripId": "viagemId",
    "vehicleId": "veiculoId",
    "alertId": "alertaId",
}
# O catalogo usa "ALTA" no exemplo de SensorTemperaturaAlerta.
_SEVERIDADE = {"ALERTA": "MEDIA", "CRITICA": "ALTA"}


def _renomear(dados: dict) -> dict:
    return {_CAMPOS.get(k, k): v for k, v in dados.items()}


def para_corporativo(nome: str, dados: dict) -> tuple[str, dict]:
    """(evento interno, dados) -> (eventType corporativo, payload)."""
    if nome != "AlertaTemperatura":
        nome_publicado = "SensorAlertaEncerrado" if nome == "AlertaTemperaturaEncerrado" else nome
        return nome_publicado, _renomear(dados)

    base = {
        "dispositivoId": dados["deviceId"],
        "viagemId": dados["tripId"],
        "cargaId": dados["shipmentId"],
    }
    extras = {
        "alertaId": dados["alertId"],
        "veiculoId": dados["vehicleId"],
        "tipoCarga": dados["tipoCarga"],
        "inicioViolacao": dados["inicioViolacao"],
    }
    posicao = {"latitude": dados.get("latitude"), "longitude": dados.get("longitude")}
    severidade = _SEVERIDADE[dados["severidade"]]
    if dados["tipo"] == "UMIDADE_ALTA":
        return "SensorUmidadeAlerta", {
            **base,
            "umidadeAtualPct": dados["valor"],
            "limiteMaxPct": dados["limiteMax"],
            **posicao,
            "severidade": severidade,
            **extras,
        }
    return "SensorTemperaturaAlerta", {
        **base,
        "temperaturaAtualC": dados["valor"],
        "limiteMinC": dados["limiteMin"],
        "limiteMaxC": dados["limiteMax"],
        **posicao,
        "severidade": severidade,
        "tipo": dados["tipo"],
        **extras,
    }


# Formato atual do siglog-wms (exchange siglog.wms.events) -> eventType corporativo.
_EVENTOS_WMS = {"MercadoriaRecebida": "CargaRecebidaNoCD", "CargaExpedida": "CargaExpedida"}


def _do_formato_wms(msg: dict) -> dict:
    pedidos = msg.get("orderIds") or []
    return {
        "eventType": _EVENTOS_WMS.get(msg["event"], msg["event"]),
        "version": str(msg.get("version", "1")),
        "eventId": msg.get("eventId"),
        "occurredAt": msg.get("timestamp"),
        "producer": "siglog-wms",
        "payload": {
            "cargaId": msg.get("cargoId") or msg.get("shipmentId"),
            "pedidoId": pedidos[0] if pedidos else msg.get("correlationId"),
            "destino": msg.get("destination"),
        },
    }


def ler_envelope(msg: dict) -> dict:
    """Garante o contrato minimo corporativo e devolve a mensagem (ja traduzida, se veio do WMS)."""
    if "eventType" not in msg and msg.get("source") == "wms" and "event" in msg:
        msg = _do_formato_wms(msg)
    faltando = [k for k in CHAVES_ENVELOPE if k not in msg]
    if faltando:
        raise EventoInvalido(f"envelope sem a(s) chave(s) {', '.join(faltando)}")
    if not isinstance(msg["payload"], dict):
        raise EventoInvalido("payload deve ser um objeto JSON")
    return msg


def ids_das_cargas(cargas: list) -> list[str]:
    """ViagemIniciada.cargas[] pode vir como ["CRG-1"] ou [{"cargaId": "CRG-1", ...}]."""
    ids = []
    for c in cargas or []:
        cid = c.get("cargaId") if isinstance(c, dict) else c
        if cid:
            ids.append(str(cid))
    return ids
