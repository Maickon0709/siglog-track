"""Publicacao de eventos no RabbitMQ no padrao corporativo (corporate/event_catalog.md):

- exchange topic unico da plataforma: siglog.events
- routing key: <modulo_curto>.<evento_snake_case>  (ex.: track.sensor_temperatura_alerta)
- envelope: eventType, version, eventId, occurredAt, producer, payload
"""

from __future__ import annotations

import json
import logging
import re
import threading
import uuid
from datetime import datetime, timezone

import pika

log = logging.getLogger("siglog-track.publicador")

VERSAO = "1.0"


def routing_key(prefixo: str, evento: str) -> str:
    """("track", "SensorTemperaturaAlerta") -> "track.sensor_temperatura_alerta"."""
    return f"{prefixo}.{re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', evento).lower()}"


def envelope(event_type: str, payload: dict, producer: str) -> dict:
    return {
        "eventType": event_type,
        "version": VERSAO,
        "eventId": str(uuid.uuid4()),
        "occurredAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "producer": producer,
        "payload": payload,
    }


class PublicadorRabbitMQ:
    """Conexao unica protegida por lock: pika nao e thread-safe."""

    def __init__(self, url: str, exchange: str, prefixo: str):
        self._params = pika.URLParameters(url)
        self._exchange = exchange
        self._prefixo = prefixo
        self._lock = threading.Lock()
        self._conn: pika.BlockingConnection | None = None
        self._canal = None

    def _conectar(self) -> None:
        self._conn = pika.BlockingConnection(self._params)
        self._canal = self._conn.channel()
        self._canal.exchange_declare(self._exchange, exchange_type="topic", durable=True)
        self._canal.confirm_delivery()

    def publicar(self, msg: dict) -> None:
        chave = routing_key(self._prefixo, msg["eventType"])
        corpo = json.dumps(msg, ensure_ascii=False).encode()
        props = pika.BasicProperties(
            content_type="application/json",
            delivery_mode=2,
            message_id=msg["eventId"],
            type=msg["eventType"],
            correlation_id=msg["payload"].get("cargaId"),
        )
        with self._lock:
            for tentativa in (1, 2):
                try:
                    if self._conn is None or self._conn.is_closed:
                        self._conectar()
                    self._canal.basic_publish(self._exchange, chave, corpo, props)
                    return
                except pika.exceptions.AMQPError:
                    self._conn = None
                    if tentativa == 2:
                        raise
                    log.warning("RabbitMQ indisponivel, reconectando")

    def fechar(self) -> None:
        with self._lock:
            if self._conn and self._conn.is_open:
                self._conn.close()


class PublicadorEmMemoria:
    """Usado nos testes: guarda as mensagens em vez de enviar."""

    def __init__(self, prefixo: str = "track"):
        self.prefixo = prefixo
        self.mensagens: list[dict] = []
        self.routing_keys: list[str] = []

    def publicar(self, msg: dict) -> None:
        self.mensagens.append(msg)
        self.routing_keys.append(routing_key(self.prefixo, msg["eventType"]))

    def fechar(self) -> None:
        pass
