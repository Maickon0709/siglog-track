"""Consumo dos eventos de WMS, Fleet e People (fila track.eventos no exchange siglog.events).

O Track declara a propria fila, a DLQ e os bindings ao conectar (operacoes idempotentes).
Mensagem que nao e JSON, fora do envelope corporativo ou que quebra o processamento recebe
nack sem requeue e vai para track.eventos.dlq, sem travar as demais.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable

import pika

log = logging.getLogger("siglog-track.consumidor")


def tratar_mensagem(corpo: bytes, processar: Callable[[dict], bool]) -> bool:
    """Decodifica e processa. Devolve True para ack e False para mandar a mensagem para a DLQ."""
    try:
        msg = json.loads(corpo)
        if not isinstance(msg, dict):
            raise ValueError("mensagem nao e um objeto JSON")
        processar(msg)
        return True
    except Exception:
        log.exception("mensagem rejeitada para a DLQ", extra={"evento": "MensagemRejeitada"})
        return False


def declarar_topologia(
    canal,
    exchange: str,
    dlx: str,
    fila: str,
    routing_keys: list[str],
    bindings_extras: dict[str, list[str]] | None = None,
) -> None:
    """Exchange da plataforma + fila quorum do Track com DLQ e um binding por evento consumido.

    `bindings_extras` liga a mesma fila a exchanges de outros squads ({exchange: [routing keys]}).
    """
    canal.exchange_declare(exchange, exchange_type="topic", durable=True)
    canal.exchange_declare(dlx, exchange_type="direct", durable=True)
    canal.queue_declare(f"{fila}.dlq", durable=True, arguments={"x-queue-type": "quorum"})
    canal.queue_bind(f"{fila}.dlq", dlx, routing_key=fila)
    canal.queue_declare(
        fila,
        durable=True,
        arguments={"x-queue-type": "quorum", "x-dead-letter-exchange": dlx, "x-dead-letter-routing-key": fila},
    )
    for chave in routing_keys:
        canal.queue_bind(fila, exchange, routing_key=chave)
    for outro_exchange, chaves in (bindings_extras or {}).items():
        canal.exchange_declare(outro_exchange, exchange_type="topic", durable=True)
        for chave in chaves:
            canal.queue_bind(fila, outro_exchange, routing_key=chave)


class ConsumidorRabbitMQ:
    def __init__(
        self,
        url: str,
        exchange: str,
        dlx: str,
        fila: str,
        routing_keys: list[str],
        processar: Callable[[dict], bool],
        bindings_extras: dict[str, list[str]] | None = None,
    ):
        self._params = pika.URLParameters(url)
        self._exchange = exchange
        self._dlx = dlx
        self._routing_keys = routing_keys
        self._fila = fila
        self._processar = processar
        self._bindings_extras = bindings_extras or {}
        self._parar = threading.Event()
        self._conn: pika.BlockingConnection | None = None

    def _callback(self, canal, metodo, _props, corpo):
        if tratar_mensagem(corpo, self._processar):
            canal.basic_ack(metodo.delivery_tag)
        else:
            canal.basic_nack(metodo.delivery_tag, requeue=False)

    def _rodar(self) -> None:
        while not self._parar.is_set():
            try:
                self._conn = pika.BlockingConnection(self._params)
                canal = self._conn.channel()
                declarar_topologia(
                    canal, self._exchange, self._dlx, self._fila, self._routing_keys, self._bindings_extras
                )
                canal.basic_qos(prefetch_count=20)
                canal.basic_consume(self._fila, self._callback)
                log.info("consumindo", extra={"evento": f"Consumindo {self._fila}"})
                while not self._parar.is_set():
                    self._conn.process_data_events(time_limit=1)
            except pika.exceptions.AMQPError:
                log.warning(
                    "sem conexao com a fila, tentando de novo em 5 s",
                    extra={"evento": f"FilaIndisponivel {self._fila}"},
                )
                self._parar.wait(5)
            finally:
                if self._conn and self._conn.is_open:
                    self._conn.close()

    def iniciar(self) -> None:
        threading.Thread(target=self._rodar, daemon=True, name=f"consumidor-{self._fila}").start()

    def parar(self) -> None:
        self._parar.set()
