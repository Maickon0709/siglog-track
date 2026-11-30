"""Situacao da carga no Track (UC09), alimentada pelos eventos de WMS, Fleet e People.

Os eventos podem chegar fora de ordem (entrega at-least-once): o status so avanca,
nunca volta, e os dados de cada etapa sao gravados mesmo quando o status ja passou dela.
"""

from __future__ import annotations

from dataclasses import dataclass

AGUARDANDO = "AGUARDANDO"
RECEBIDA_NO_CD = "RECEBIDA_NO_CD"
EXPEDIDA = "EXPEDIDA"
EM_TRANSITO = "EM_TRANSITO"
_ORDEM = [AGUARDANDO, RECEBIDA_NO_CD, EXPEDIDA, EM_TRANSITO]


class EventoInvalido(ValueError):
    pass


@dataclass
class Carga:
    carga_id: str
    status: str = AGUARDANDO
    pedido_id: str | None = None
    cd_id: str | None = None
    manifesto_id: str | None = None
    volumes: int | None = None
    viagem_id: str | None = None
    veiculo_id: str | None = None
    motorista_id: str | None = None
    previsao_chegada: str | None = None
    recebida_em: str | None = None
    expedida_em: str | None = None
    viagem_iniciada_em: str | None = None

    def _avancar(self, status: str) -> None:
        if _ORDEM.index(status) > _ORDEM.index(self.status):
            self.status = status

    def receber_no_cd(self, pedido_id: str | None, cd_id: str | None, quando: str) -> None:
        self.pedido_id = pedido_id or self.pedido_id
        self.cd_id = cd_id or self.cd_id
        self.recebida_em = quando
        self._avancar(RECEBIDA_NO_CD)

    def expedir(
        self, pedido_id: str | None, cd_id: str | None, manifesto_id: str | None, volumes: int | None, quando: str
    ) -> None:
        self.pedido_id = pedido_id or self.pedido_id
        self.cd_id = cd_id or self.cd_id
        self.manifesto_id = manifesto_id
        self.volumes = volumes
        self.expedida_em = quando
        self._avancar(EXPEDIDA)

    def iniciar_viagem(
        self,
        viagem_id: str,
        veiculo_id: str | None,
        motorista_id: str | None,
        previsao_chegada: str | None,
        quando: str,
    ) -> None:
        self.viagem_id = viagem_id
        self.veiculo_id = veiculo_id
        self.motorista_id = motorista_id or self.motorista_id
        self.previsao_chegada = previsao_chegada
        self.viagem_iniciada_em = quando
        self._avancar(EM_TRANSITO)

    def para_dict(self) -> dict:
        return {
            "cargaId": self.carga_id,
            "status": self.status,
            "pedidoId": self.pedido_id,
            "cdId": self.cd_id,
            "manifestoId": self.manifesto_id,
            "volumes": self.volumes,
            "viagemId": self.viagem_id,
            "veiculoId": self.veiculo_id,
            "motoristaId": self.motorista_id,
            "previsaoChegadaAt": self.previsao_chegada,
            "recebidaNoCdAt": self.recebida_em,
            "expedidaAt": self.expedida_em,
            "viagemIniciadaAt": self.viagem_iniciada_em,
        }


def exigir(payload: dict, *campos: str) -> None:
    faltando = [c for c in campos if not payload.get(c)]
    if faltando:
        raise EventoInvalido(f"payload sem o(s) campo(s) {', '.join(faltando)}")
