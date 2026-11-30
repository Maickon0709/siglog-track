"""API REST do SIG-Log Track (sensor). OpenAPI 3.0 em /docs e /openapi.json."""

from __future__ import annotations

import hmac
import json
import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from src.api.openapi30 import para_openapi_30
from src.api.seguranca import exigir_squad, squad_autenticado
from src.application.servico_telemetria import DispositivoNaoEncontrado, ServicoTelemetria
from src.config import settings
from src.domain.sinistro import TIPOS_SINISTRO, SinistroInvalido
from src.infrastructure.consumidor import ConsumidorRabbitMQ
from src.infrastructure.publicador import PublicadorRabbitMQ
from src.infrastructure.repositorio import RepositorioEmMemoria


class LogJson(logging.Formatter):
    """Log estruturado no formato do kit: timestamp, service, event, level."""

    def format(self, record):
        dados = {
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "service": settings.SERVICE_NAME,
            "event": getattr(record, "evento", record.getMessage()),
            "level": record.levelname,
        }
        for campo in ("eventId", "cargaId", "shipmentId", "status"):
            if hasattr(record, campo):
                dados[campo] = getattr(record, campo)
        if "cargaId" in dados or "shipmentId" in dados:
            dados["correlation_id"] = dados.get("cargaId") or dados.get("shipmentId")
        if record.exc_info:
            dados["erro"] = self.formatException(record.exc_info)
        return json.dumps(dados, ensure_ascii=False)


_handler = logging.StreamHandler()
_handler.setFormatter(LogJson())
logging.getLogger("siglog-track").handlers = [_handler]
logging.getLogger("siglog-track").setLevel(logging.INFO)
logging.getLogger("siglog-track").propagate = False


class DispositivoIn(BaseModel):
    deviceId: str = Field(examples=["IOT-001"])
    shipmentId: str = Field(examples=["CRG-2026-0311"], description="cargaId do WMS (CargaRecebidaNoCD/CargaExpedida)")
    vehicleId: str | None = Field(None, examples=["VEI-042"], description="veiculoId do Fleet")
    tripId: str | None = Field(None, examples=["VGM-2026-0088"], description="viagemId do Fleet (ViagemIniciada)")
    tipoCarga: str = Field("VACINA", description="VACINA, RESFRIADO, CONGELADO, AMBIENTE ou outro")
    tempMin: float | None = None
    tempMax: float | None = None
    umidadeMax: float | None = None


class LeituraIn(BaseModel):
    deviceId: str
    temperatura: float = Field(ge=-60, le=100)
    umidade: float | None = Field(None, ge=0, le=100)
    bateria: int | None = Field(None, ge=0, le=100)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    timestamp: datetime | None = None


class SinistroIn(BaseModel):
    cargaId: str = Field(examples=["CRG-2026-0311"])
    tipoSinistro: str = Field(examples=["AVARIA"], description=", ".join(sorted(TIPOS_SINISTRO)))
    descricao: str = Field(min_length=5, max_length=1000, examples=["Porta do bau aberta durante a viagem"])
    latitude: float | None = Field(None, ge=-90, le=90, description="Se vazio, usa a ultima posicao do sensor")
    longitude: float | None = Field(None, ge=-180, le=180)
    boletimOcorrencia: str | None = Field(None, description="Obrigatorio para ROUBO")


def criar_app(servico: ServicoTelemetria | None = None, iniciar_monitor: bool = True) -> FastAPI:
    if servico is None:
        servico = ServicoTelemetria(
            RepositorioEmMemoria(settings.HISTORICO_MAX_POR_CARGA),
            PublicadorRabbitMQ(settings.RABBITMQ_URL, settings.EXCHANGE, settings.ROUTING_PREFIX),
            settings.PRODUCER,
            settings.OFFLINE_SEGUNDOS,
        )

    @asynccontextmanager
    async def ciclo_de_vida(_app):
        parar = threading.Event()

        def monitor():
            while not parar.wait(10):
                servico.verificar_offline()

        consumidor = None
        if iniciar_monitor:
            threading.Thread(target=monitor, daemon=True, name="monitor-offline").start()
            if settings.CONSUMIR_EVENTOS:
                consumidor = ConsumidorRabbitMQ(
                    settings.RABBITMQ_URL,
                    settings.EXCHANGE,
                    settings.EXCHANGE_DLX,
                    settings.FILA_EVENTOS,
                    list(settings.EVENTOS_CONSUMIDOS),
                    servico.processar_evento_externo,
                    {settings.EXCHANGE_WMS_LEGADO: settings.EVENTOS_WMS_LEGADO},
                )
                consumidor.iniciar()
        yield
        parar.set()
        if consumidor:
            consumidor.parar()
        servico.publicador.fechar()

    app = FastAPI(
        title="SIG-Log Track — Rastreamento & Telemetria IoT (Squad 03)",
        version="2.0.0",
        description="Consultas e cadastro exigem o header **X-API-Key** do seu squad. "
        "O sensor usa **X-Device-Key** em `/sensor-readings`.",
        lifespan=ciclo_de_vida,
    )

    def _openapi():
        if app.openapi_schema is None:
            app.openapi_schema = para_openapi_30(app)
        return app.openapi_schema

    app.openapi = _openapi
    vincula = Depends(exigir_squad(settings.SQUADS_QUE_VINCULAM_DISPOSITIVOS))
    registra_sinistro = Depends(exigir_squad(settings.SQUADS_QUE_REGISTRAM_SINISTROS))
    consulta = Depends(squad_autenticado)
    app.state.servico = servico

    def _disp_out(d):
        return {
            "deviceId": d.device_id,
            "shipmentId": d.shipment_id,
            "vehicleId": d.vehicle_id,
            "tripId": d.trip_id,
            "tipoCarga": d.tipo_carga,
            "faixa": {"tempMin": d.faixa.temp_min, "tempMax": d.faixa.temp_max, "umidadeMax": d.faixa.umidade_max},
            "ultimaLeitura": d.ultima_leitura.isoformat().replace("+00:00", "Z") if d.ultima_leitura else None,
            "online": bool(d.ultima_recepcao) and not d.offline_notificado,
            "alertasAtivos": list(d.ativas),
        }

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.post("/devices", status_code=201, tags=["dispositivos"], dependencies=[vincula])
    def registrar_dispositivo(body: DispositivoIn):
        d = servico.registrar_dispositivo(
            body.deviceId,
            body.shipmentId,
            body.tipoCarga,
            body.vehicleId,
            body.tripId,
            body.tempMin,
            body.tempMax,
            body.umidadeMax,
        )
        return _disp_out(d)

    @app.get("/devices/{device_id}", tags=["dispositivos"], dependencies=[consulta])
    def obter_dispositivo(device_id: str):
        d = servico.repo.dispositivo(device_id)
        if d is None:
            raise HTTPException(404, "dispositivo nao registrado")
        return _disp_out(d)

    @app.post("/sensor-readings", status_code=202, tags=["telemetria"])
    def receber_leitura(body: LeituraIn, x_device_key: str = Header(default="")):
        if not hmac.compare_digest(x_device_key, settings.DEVICE_API_KEY):
            raise HTTPException(401, "X-Device-Key invalida")
        ts = body.timestamp
        if ts is not None and ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        try:
            eventos = servico.receber_leitura(
                body.deviceId, body.temperatura, body.umidade, body.bateria, body.latitude, body.longitude, ts
            )
        except DispositivoNaoEncontrado:
            raise HTTPException(404, "dispositivo nao registrado: faca POST /devices primeiro") from None
        return {"eventos": eventos}

    @app.get("/shipments/{shipment_id}", tags=["consultas"], dependencies=[consulta])
    def status_carga(shipment_id: str):
        """UC09: RECEBIDA_NO_CD -> EXPEDIDA (WMS) -> EM_TRANSITO (ViagemIniciada do Fleet)."""
        carga = servico.status_carga(shipment_id)
        if carga is None:
            raise HTTPException(404, "carga sem eventos do WMS ou do Fleet ainda")
        return carga

    @app.get("/tracking/orders/{order_id}", tags=["consultas"], dependencies=[consulta])
    def rastreamento_do_pedido(order_id: str):
        """Rastreamento por pedido no formato que o portal do Customer (Squad 06) consome."""
        rastreamento = servico.rastreamento_do_pedido(order_id)
        if rastreamento is None:
            raise HTTPException(404, "pedido sem carga rastreada")
        return rastreamento

    @app.get("/shipments/{shipment_id}/location", tags=["consultas"], dependencies=[consulta])
    def localizacao(shipment_id: str):
        loc = servico.localizacao(shipment_id)
        if loc is None:
            raise HTTPException(404, "sem posicao para esta carga")
        return loc

    @app.get("/shipments/{shipment_id}/history", tags=["consultas"], dependencies=[consulta])
    def historico(shipment_id: str, limit: int = Query(100, ge=1, le=5000)):
        return servico.historico(shipment_id, limit)

    @app.get("/alerts", tags=["consultas"], dependencies=[consulta])
    def alertas(shipmentId: str | None = None):
        return servico.alertas(shipmentId)

    @app.post("/incidents", status_code=201, tags=["sinistros"], dependencies=[registra_sinistro])
    def registrar_sinistro(body: SinistroIn):
        """UC10: registra o sinistro e publica SinistroRegistrado."""
        try:
            return servico.registrar_sinistro(
                body.cargaId,
                body.tipoSinistro,
                body.descricao,
                body.latitude,
                body.longitude,
                body.boletimOcorrencia,
            )
        except SinistroInvalido as erro:
            raise HTTPException(422, str(erro)) from None

    @app.get("/incidents", tags=["sinistros"], dependencies=[consulta])
    def sinistros(cargaId: str | None = None):
        return servico.sinistros(cargaId)

    return app


app = criar_app()
