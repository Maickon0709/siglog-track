"""Repositorio em memoria.

Para o projeto final, troque por uma implementacao MongoDB com os mesmos
metodos (colecoes: dispositivos, leituras, alertas, cargas, rotas, sinistros, processed_events).
"""

from __future__ import annotations

import threading
from collections import defaultdict, deque

from src.domain.carga import Carga
from src.domain.monitoramento import Dispositivo
from src.domain.rastreamento import RotaDaCarga


class RepositorioEmMemoria:
    def __init__(self, historico_max: int):
        self.lock = threading.RLock()
        self._dispositivos: dict[str, Dispositivo] = {}
        self._historico: dict[str, deque] = defaultdict(lambda: deque(maxlen=historico_max))
        self._alertas: list[dict] = []
        self._cargas: dict[str, Carga] = {}
        self._rotas: dict[str, RotaDaCarga] = {}
        self._sinistros: list[dict] = []
        self._motorista_por_viagem: dict[str, str] = {}
        self._eventos_processados: set[str] = set()

    def salvar_dispositivo(self, disp: Dispositivo) -> None:
        self._dispositivos[disp.device_id] = disp

    def dispositivo(self, device_id: str) -> Dispositivo | None:
        return self._dispositivos.get(device_id)

    def dispositivos(self) -> list[Dispositivo]:
        return list(self._dispositivos.values())

    def registrar_leitura(self, shipment_id: str, registro: dict) -> None:
        self._historico[shipment_id].append(registro)

    def historico(self, shipment_id: str, limite: int) -> list[dict]:
        return list(self._historico.get(shipment_id, ()))[-limite:]

    def registrar_alerta(self, alerta: dict) -> None:
        self._alertas.append(alerta)

    def encerrar_alerta(self, alert_id: str, dados: dict) -> None:
        for a in self._alertas:
            if a["alertId"] == alert_id:
                a.update(
                    status="ENCERRADO",
                    fimViolacao=dados["fimViolacao"],
                    duracaoSegundos=dados["duracaoSegundos"],
                    valorExtremo=dados["valorExtremo"],
                )

    def alertas(self, shipment_id: str | None = None) -> list[dict]:
        return [a for a in self._alertas if shipment_id is None or a["shipmentId"] == shipment_id]

    def carga(self, carga_id: str) -> Carga | None:
        return self._cargas.get(carga_id)

    def cargas_da_viagem(self, viagem_id: str) -> list[Carga]:
        return [c for c in self._cargas.values() if c.viagem_id == viagem_id]

    def cargas_do_pedido(self, pedido_id: str) -> list[Carga]:
        return [c for c in self._cargas.values() if c.pedido_id == pedido_id]

    def salvar_carga(self, carga: Carga) -> None:
        self._cargas[carga.carga_id] = carga

    def rota(self, carga_id: str) -> RotaDaCarga | None:
        return self._rotas.get(carga_id)

    def salvar_rota(self, rota: RotaDaCarga) -> None:
        self._rotas[rota.carga_id] = rota

    def registrar_motorista(self, viagem_id: str, motorista_id: str) -> None:
        self._motorista_por_viagem[viagem_id] = motorista_id

    def motorista_da_viagem(self, viagem_id: str) -> str | None:
        return self._motorista_por_viagem.get(viagem_id)

    def registrar_sinistro(self, sinistro: dict) -> None:
        self._sinistros.append(sinistro)

    def sinistros(self, carga_id: str | None = None) -> list[dict]:
        return [s for s in self._sinistros if carga_id is None or s["cargaId"] == carga_id]

    def evento_ja_processado(self, event_id: str) -> bool:
        return event_id in self._eventos_processados

    def marcar_evento_processado(self, event_id: str) -> None:
        self._eventos_processados.add(event_id)
