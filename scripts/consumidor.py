"""Exemplo de consumidor dos eventos do Track para os outros squads (Fleet, Finance, Customer...).

Padrao corporativo (corporate/event_catalog.md):
  exchange  siglog.events (topic)
  routing   track.<evento_snake_case>      ex.: track.sensor_temperatura_alerta
  envelope  eventType, version, eventId, occurredAt, producer, payload

Cada squad cria a PROPRIA fila e escolhe os bindings. Copie este arquivo e troque o corpo de `tratar()`.
Em outra linguagem a ideia e a mesma: consumir a fila, dar ack depois de processar, nack (sem requeue)
para mandar mensagens com erro para a DLQ e registrar o eventId para nao processar duas vezes.

Uso:
    pip install pika
    python scripts/consumidor.py fleet
    python scripts/consumidor.py finance
"""

import json
import os
import sys

import pika

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
BINDINGS = {
    "fleet": ["track.sensor_temperatura_alerta", "track.sinistro_registrado", "track.dispositivo_offline"],
    "finance": ["track.sinistro_registrado", "track.sensor_alerta_encerrado"],
}

processados: set[str] = set()  # no projeto real: tabela processed_events no banco do modulo


def tratar(modulo: str, msg: dict) -> None:
    evento, p = msg["eventType"], msg["payload"]
    if evento == "SensorTemperaturaAlerta":
        print(
            f"[{modulo}] ALERTA {p['severidade']}: carga {p['cargaId']} a {p['temperaturaAtualC']} °C "
            f"(faixa {p['limiteMinC']}..{p['limiteMaxC']}) na viagem {p['viagemId']}"
        )
    elif evento == "SinistroRegistrado":
        print(f"[{modulo}] SINISTRO {p['tipoSinistro']} na carga {p['cargaId']}: {p['descricao']}")
    elif evento == "SensorAlertaEncerrado":
        print(f"[{modulo}] carga {p['cargaId']}: {p['duracaoSegundos'] / 60:.1f} min fora da faixa")
    elif evento == "DispositivoOffline":
        print(f"[{modulo}] sensor {p['dispositivoId']} sem sinal ha {p['segundosSemSinal']} s")


def main() -> None:
    modulo = sys.argv[1] if len(sys.argv) > 1 else "fleet"
    fila = f"{modulo}.track.exemplo"

    conn = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
    canal = conn.channel()
    canal.exchange_declare("siglog.events", exchange_type="topic", durable=True)
    canal.exchange_declare("siglog.events.dlx", exchange_type="direct", durable=True)
    canal.queue_declare(f"{fila}.dlq", durable=True)
    canal.queue_bind(f"{fila}.dlq", "siglog.events.dlx", routing_key=fila)
    canal.queue_declare(
        fila, durable=True, arguments={"x-dead-letter-exchange": "siglog.events.dlx", "x-dead-letter-routing-key": fila}
    )
    for chave in BINDINGS.get(modulo, ["track.#"]):
        canal.queue_bind(fila, "siglog.events", routing_key=chave)
    canal.basic_qos(prefetch_count=10)

    def callback(ch, method, _props, corpo):
        try:
            msg = json.loads(corpo)
            if msg["eventId"] not in processados:  # idempotencia
                tratar(modulo, msg)
                processados.add(msg["eventId"])
            ch.basic_ack(method.delivery_tag)
        except Exception as erro:
            print(f"[{modulo}] mensagem enviada para a DLQ: {erro}")
            ch.basic_nack(method.delivery_tag, requeue=False)

    canal.basic_consume(fila, callback)
    print(f"Consumindo {fila}. Ctrl+C para sair.")
    try:
        canal.start_consuming()
    except KeyboardInterrupt:
        conn.close()


if __name__ == "__main__":
    main()
