"""Demo ao vivo: a viagem da carga do sensor fisico, um squad por vez (aperte Enter a cada etapa).

Publica no RabbitMQ os eventos que WMS, People e Fleet enviariam para a carga CRG-001 (pedido PED-001)
e mostra o status no Track depois de cada um. No fim, mostra a visao do portal do Customer.

Uso (com o docker compose no ar e o sensor vinculado a CRG-001):
    python -m scripts.demo_viagem
"""

import argparse
import json
import time

from scripts.teste_ponta_a_ponta import CHAVE_SQUAD, TRACK, evento, http, publicar


def status(carga):
    codigo, dados = http("GET", f"{TRACK}/shipments/{carga}", headers=CHAVE_SQUAD)
    return dados["status"] if codigo == 200 else "ainda sem eventos dos outros squads"


def etapa(titulo, routing_key, event_type, producer, payload, carga):
    input(f"\n[Enter] {titulo}")
    publicar(routing_key, evento(event_type, producer, payload))
    time.sleep(1.5)
    print(f"   {producer} publicou {event_type}  ->  carga {carga}: {status(carga)}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--carga", default="CRG-001")
    p.add_argument("--pedido", default="PED-001")
    a = p.parse_args()
    carga, pedido = a.carga, a.pedido

    print(f"Carga {carga} (pedido {pedido}) -> status atual: {status(carga)}")
    etapa(
        "WMS recebe a carga no CD",
        "wms.carga_recebida_no_cd",
        "CargaRecebidaNoCD",
        "siglog-wms",
        {"cargaId": carga, "pedidoId": pedido, "cdId": "CD-RECIFE", "docaRecebimento": "D1"},
        carga,
    )
    etapa(
        "WMS expede a carga",
        "wms.carga_expedida",
        "CargaExpedida",
        "siglog-wms",
        {"cargaId": carga, "pedidoId": pedido, "cdId": "CD-RECIFE", "manifestoId": "MAN-001", "volumes": 2},
        carga,
    )
    etapa(
        "People escala o motorista",
        "people.motorista_escalado",
        "MotoristaEscalado",
        "siglog-people",
        {"escalaId": "ESC-001", "motoristaId": "MOT-001", "viagemId": "VGM-001"},
        carga,
    )
    etapa(
        "Fleet inicia a viagem",
        "fleet.viagem_iniciada",
        "ViagemIniciada",
        "siglog-fleet",
        {"viagemId": "VGM-001", "rotaId": "ROT-001", "veiculoId": "VEI-042", "cargas": [carga]},
        carga,
    )

    input("\n[Enter] Visao do portal do cliente (Customer)")
    _, rastreio = http("GET", f"{TRACK}/tracking/orders/{pedido}", headers={"X-API-Key": "dev-customer"})
    print(json.dumps(rastreio, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
