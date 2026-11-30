"""Sinistro: ocorrencia critica com a carga em transito (acidente, roubo, avaria grave)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

TIPOS_SINISTRO = {"ACIDENTE", "ROUBO", "AVARIA", "EXTRAVIO", "OUTRO"}


class SinistroInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Sinistro:
    carga_id: str
    tipo: str
    descricao: str
    latitude: float | None = None
    longitude: float | None = None
    viagem_id: str | None = None
    boletim_ocorrencia: str | None = None
    sinistro_id: str = field(default_factory=lambda: f"SIN-{uuid.uuid4().hex[:8].upper()}")
    registrado_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self):
        if self.tipo not in TIPOS_SINISTRO:
            raise SinistroInvalido(f"tipoSinistro deve ser um de {sorted(TIPOS_SINISTRO)}")
        if self.tipo == "ROUBO" and not self.boletim_ocorrencia:
            raise SinistroInvalido("sinistro de ROUBO exige o numero do boletim de ocorrencia")

    def dados(self) -> dict:
        return {
            "sinistroId": self.sinistro_id,
            "cargaId": self.carga_id,
            "viagemId": self.viagem_id,
            "tipoSinistro": self.tipo,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "descricao": self.descricao,
            "boletimOcorrencia": self.boletim_ocorrencia,
            "registradoEm": self.registrado_em.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
