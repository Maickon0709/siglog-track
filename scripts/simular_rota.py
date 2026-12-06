"""Simula o celular do motorista andando do CD ate o destino (plano B da demo ou teste sem celular).

Define o destino da carga, envia uma posicao a cada poucos segundos (como a pagina /motorista) e, ao entrar
no raio do destino, o Track publica CargaChegouAoDestino. Acompanhe em http://localhost:8003/acompanhar/PED-001

Uso (com o docker compose no ar e o sensor vinculado a CRG-001):
    python -m scripts.simular_rota
    python -m scripts.simular_rota --passos 20 --intervalo 1
"""

import argparse
import time

from scripts.teste_ponta_a_ponta import CHAVE_SENSOR, CHAVE_SQUAD, TRACK, http

# CD em Recife (Cais do Apolo) -> Hospital da Restauracao
ORIGEM = (-8.0590, -34.8735)
DESTINO = (-8.0482, -34.8902)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--carga", default="CRG-001")
    p.add_argument("--passos", type=int, default=40)
    p.add_argument("--intervalo", type=float, default=3.0, help="segundos entre posicoes")
    a = p.parse_args()

    codigo, destino = http(
        "PUT",
        f"{TRACK}/shipments/{a.carga}/destination",
        {"latitude": DESTINO[0], "longitude": DESTINO[1], "raioMetros": 200, "nome": "Hospital da Restauracao"},
        CHAVE_SQUAD,
    )
    if codigo != 200:
        raise SystemExit(f"Nao consegui definir o destino ({codigo}): {destino}. A carga esta vinculada?")
    print(f"Destino: {destino['nome']} a {destino['distanciaMetros'] or '?'} m")

    for i in range(a.passos + 1):
        f = i / a.passos
        lat = ORIGEM[0] + (DESTINO[0] - ORIGEM[0]) * f
        lon = ORIGEM[1] + (DESTINO[1] - ORIGEM[1]) * f
        corpo = {
            "cargaId": a.carga,
            "latitude": lat,
            "longitude": lon,
            "velocidadeKmh": 38.0,
            "rastreadorId": "SIMULADOR",
        }
        codigo, r = http("POST", f"{TRACK}/positions", corpo, CHAVE_SENSOR)
        if codigo != 202:
            raise SystemExit(f"Erro {codigo} ao enviar a posicao: {r}")
        extra = " -> CHEGOU AO DESTINO" if "CargaChegouAoDestino" in r.get("eventos", []) else ""
        print(f"{i:>3}/{a.passos}  {lat:.5f}, {lon:.5f}  faltam {r.get('distanciaDestinoMetros')} m{extra}")
        time.sleep(a.intervalo)


if __name__ == "__main__":
    main()
