import os

APP_NAME = os.getenv("APP_NAME", "siglog-track")
APP_PORT = int(os.getenv("APP_PORT", "8003"))
# HTTPS para o celular liberar a localizacao (pagina /motorista). Sem certificado, so o HTTP sobe.
HTTPS_PORT = int(os.getenv("HTTPS_PORT", "8443"))
HTTPS_CERT = os.getenv("HTTPS_CERT", "certs/track.crt")
HTTPS_KEY = os.getenv("HTTPS_KEY", "certs/track.key")

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
# Padrao corporativo (corporate/event_catalog.md): um exchange topic unico para a plataforma,
# routing key <modulo_curto>.<evento_snake_case> e envelope eventType/version/eventId/occurredAt/producer/payload.
EXCHANGE = os.getenv("RABBITMQ_EXCHANGE", "siglog.events")
ROUTING_PREFIX = "track"
PRODUCER = "siglog-track"
SERVICE_NAME = APP_NAME

# Consumo dos eventos de WMS, Fleet e People. O proprio Track declara a fila, a DLQ e os bindings.
CONSUMIR_EVENTOS = os.getenv("CONSUMIR_EVENTOS", "false").lower() == "true"
FILA_EVENTOS = os.getenv("FILA_EVENTOS", "track.eventos")
EXCHANGE_DLX = os.getenv("RABBITMQ_DLX", "siglog.events.dlx")
EVENTOS_CONSUMIDOS = {
    "wms.carga_recebida_no_cd": "CargaRecebidaNoCD",
    "wms.carga_expedida": "CargaExpedida",
    "fleet.viagem_iniciada": "ViagemIniciada",
    "people.motorista_escalado": "MotoristaEscalado",
}
# O WMS ainda publica no proprio exchange, fora do envelope corporativo. O Track tambem escuta la
# e a ACL traduz (MercadoriaRecebida -> CargaRecebidaNoCD, CargaExpedida -> CargaExpedida).
EXCHANGE_WMS_LEGADO = os.getenv("RABBITMQ_EXCHANGE_WMS", "siglog.wms.events")
EVENTOS_WMS_LEGADO = ["wms.mercadoria.recebida.v1", "wms.carga.expedida.v1"]

DEVICE_API_KEY = os.getenv("DEVICE_API_KEY", "troque-esta-chave")
OFFLINE_SEGUNDOS = int(os.getenv("OFFLINE_SEGUNDOS", "60"))
HISTORICO_MAX_POR_CARGA = int(os.getenv("HISTORICO_MAX_POR_CARGA", "5000"))


def _ler_chaves(valor: str) -> dict[str, str]:
    """ "fleet=abc,finance=def" -> {"abc": "fleet", "def": "finance"} (chave -> squad)."""
    chaves = {}
    for par in filter(None, (p.strip() for p in valor.split(","))):
        squad, _, chave = par.partition("=")
        if squad and chave:
            chaves[chave.strip()] = squad.strip().lower()
    return chaves


# Uma chave por squad que consome a API REST do Track. Em producao, defina via secret:
#   SQUAD_API_KEYS="wms=...,fleet=...,finance=...,people=...,customer=...,track=..."
SQUAD_API_KEYS = _ler_chaves(
    os.getenv(
        "SQUAD_API_KEYS",
        "wms=dev-wms,fleet=dev-fleet,finance=dev-finance,people=dev-people,customer=dev-customer,track=dev-track",
    )
)

# Quais squads podem vincular sensores a cargas (POST /devices) e registrar sinistros (POST /incidents).
SQUADS_QUE_VINCULAM_DISPOSITIVOS = {"wms", "fleet", "track"}
SQUADS_QUE_REGISTRAM_SINISTROS = {"fleet", "track"}
