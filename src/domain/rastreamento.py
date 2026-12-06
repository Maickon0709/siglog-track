"""Rastreamento em tempo real da carga: posicao do rastreador (celular do motorista) e geofencing do destino.

O sensor ESP32 nao tem GPS: ele mede a condicao do bau. A posicao vem do rastreador (a pagina /motorista
aberta no celular, que usa o GPS do aparelho). Sem I/O: recebe estado e posicao e devolve eventos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

RAIO_TERRA_METROS = 6_371_000
RAIO_DESTINO_PADRAO_METROS = 200.0
# Posicao do rastreador vale para as leituras do sensor enquanto for recente.
VALIDADE_POSICAO_SEGUNDOS = 120


@dataclass(frozen=True)
class Posicao:
    latitude: float
    longitude: float
    timestamp: datetime
    precisao_metros: float | None = None
    velocidade_kmh: float | None = None


@dataclass(frozen=True)
class Destino:
    latitude: float
    longitude: float
    raio_metros: float = RAIO_DESTINO_PADRAO_METROS
    nome: str | None = None


@dataclass
class RotaDaCarga:
    """Agregado do rastreamento de uma carga: destino, ultima posicao e chegada (geofencing)."""

    carga_id: str
    destino: Destino | None = None
    ultima: Posicao | None = None
    rastreador_id: str | None = None
    chegou_em: datetime | None = None
    trajeto: list[Posicao] = field(default_factory=list)

    def posicao_recente(self, agora: datetime) -> Posicao | None:
        if self.ultima is None:
            return None
        if (agora - self.ultima.timestamp).total_seconds() > VALIDADE_POSICAO_SEGUNDOS:
            return None
        return self.ultima

    def distancia_ao_destino(self) -> float | None:
        if self.destino is None or self.ultima is None:
            return None
        return distancia_metros(
            self.ultima.latitude, self.ultima.longitude, self.destino.latitude, self.destino.longitude
        )


def distancia_metros(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia em metros entre dois pontos (formula de haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * RAIO_TERRA_METROS * math.asin(math.sqrt(a))


def _iso(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def definir_destino(rota: RotaDaCarga, destino: Destino) -> None:
    """Novo destino: a chegada volta a ser monitorada."""
    rota.destino = destino
    rota.chegou_em = None


def processar_posicao(
    rota: RotaDaCarga, posicao: Posicao, vinculo: dict, rastreador_id: str, trajeto_max: int = 2000
) -> list[tuple[str, dict]]:
    """Guarda a posicao e devolve PosicaoAtualizada e, uma unica vez, CargaChegouAoDestino."""
    rota.ultima = posicao
    rota.rastreador_id = rastreador_id
    rota.trajeto.append(posicao)
    del rota.trajeto[:-trajeto_max]

    eventos: list[tuple[str, dict]] = [
        (
            "PosicaoAtualizada",
            {**vinculo, "deviceId": rastreador_id, "latitude": posicao.latitude, "longitude": posicao.longitude},
        )
    ]
    distancia = rota.distancia_ao_destino()
    if distancia is not None and rota.chegou_em is None and distancia <= rota.destino.raio_metros:
        rota.chegou_em = posicao.timestamp
        eventos.append(
            (
                "CargaChegouAoDestino",
                {
                    **vinculo,
                    "deviceId": rastreador_id,
                    "destino": rota.destino.nome,
                    "latitude": posicao.latitude,
                    "longitude": posicao.longitude,
                    "distanciaMetros": round(distancia, 1),
                    "raioMetros": rota.destino.raio_metros,
                    "chegadaEm": _iso(posicao.timestamp),
                },
            )
        )
    return eventos
