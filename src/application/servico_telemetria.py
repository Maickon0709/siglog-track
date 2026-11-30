"""Casos de uso: UC01 registrar dispositivo, UC02-04 receber leituras,
UC05-06 consultas, UC07-08 detectar condicao critica e gerar alerta,
UC09 atualizar status da carga (eventos de WMS, Fleet e People),
UC10 registrar sinistro."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from src.domain.carga import EM_TRANSITO, Carga, exigir
from src.domain.monitoramento import (
    FAIXAS_POR_TIPO,
    Dispositivo,
    Faixa,
    Leitura,
    processar_leitura,
    verificar_offline,
)
from src.domain.sinistro import Sinistro
from src.infrastructure import metricas
from src.infrastructure.acl_corporativa import ids_das_cargas, ler_envelope, para_corporativo
from src.infrastructure.publicador import envelope

log = logging.getLogger("siglog-track")

TOLERANCIA_RELOGIO = timedelta(minutes=5)


class DispositivoNaoEncontrado(Exception):
    pass


class ServicoTelemetria:
    def __init__(self, repo, publicador, producer: str, offline_segundos: int):
        self.repo = repo
        self.publicador = publicador
        self.producer = producer
        self.offline_segundos = offline_segundos
        self._tratadores = {
            "CargaRecebidaNoCD": self._carga_recebida_no_cd,
            "CargaExpedida": self._carga_expedida,
            "ViagemIniciada": self._viagem_iniciada,
            "MotoristaEscalado": self._motorista_escalado,
        }

    def _publicar(self, nome: str, dados: dict) -> None:
        event_type, payload = para_corporativo(nome, dados)
        msg = envelope(event_type, payload, self.producer)
        try:
            self.publicador.publicar(msg)
            metricas.eventos_publicados_total.labels(event_type).inc()
        except Exception:
            # A leitura nao e perdida (ja esta no historico); so o evento falhou.
            metricas.erros_publicacao_total.inc()
            log.exception("falha ao publicar", extra={"evento": event_type, "eventId": msg["eventId"]})
            return
        if event_type != "TemperaturaAtualizada":
            log.info(
                event_type,
                extra={"evento": event_type, "eventId": msg["eventId"], "cargaId": payload.get("cargaId")},
            )

    def registrar_dispositivo(
        self,
        device_id: str,
        shipment_id: str,
        tipo_carga: str,
        vehicle_id: str | None = None,
        trip_id: str | None = None,
        temp_min: float | None = None,
        temp_max: float | None = None,
        umidade_max: float | None = None,
    ) -> Dispositivo:
        padrao = FAIXAS_POR_TIPO.get(tipo_carga.upper(), Faixa(None, None))
        faixa = Faixa(
            temp_min if temp_min is not None else padrao.temp_min,
            temp_max if temp_max is not None else padrao.temp_max,
            umidade_max if umidade_max is not None else padrao.umidade_max,
        )
        disp = Dispositivo(
            device_id=device_id,
            shipment_id=shipment_id,
            tipo_carga=tipo_carga.upper(),
            faixa=faixa,
            vehicle_id=vehicle_id,
            trip_id=trip_id,
        )
        with self.repo.lock:
            anterior = self.repo.dispositivo(device_id)
            if anterior and anterior.shipment_id == shipment_id:
                # Re-vinculo da mesma carga (ex.: troca de veiculo): mantem o estado dos alertas.
                disp.ativas, disp.fora_seguidas = anterior.ativas, anterior.fora_seguidas
                disp.primeira_fora, disp.extremo_fora = anterior.primeira_fora, anterior.extremo_fora
                disp.ultima_leitura = anterior.ultima_leitura
                disp.ultima_recepcao = anterior.ultima_recepcao
            self.repo.salvar_dispositivo(disp)
        log.info("DispositivoRegistrado", extra={"evento": "DispositivoRegistrado", "shipmentId": shipment_id})
        return disp

    def receber_leitura(
        self,
        device_id: str,
        temperatura: float,
        umidade: float | None,
        bateria: int | None,
        latitude: float | None,
        longitude: float | None,
        timestamp: datetime | None,
    ) -> list[str]:
        agora = datetime.now(timezone.utc)
        # Relogio do sensor ausente ou muito diferente do servidor -> usa a hora do servidor.
        if timestamp is None or abs(timestamp - agora) > TOLERANCIA_RELOGIO:
            timestamp = agora
        leitura = Leitura(temperatura, timestamp, umidade, bateria, latitude, longitude)

        with self.repo.lock:
            disp = self.repo.dispositivo(device_id)
            if disp is None:
                raise DispositivoNaoEncontrado(device_id)
            eventos = processar_leitura(disp, leitura, agora)
            self.repo.registrar_leitura(
                disp.shipment_id,
                {
                    "deviceId": device_id,
                    "timestamp": timestamp.isoformat().replace("+00:00", "Z"),
                    "temperatura": temperatura,
                    "umidade": umidade,
                    "bateria": bateria,
                    "latitude": latitude,
                    "longitude": longitude,
                },
            )
            for nome, dados in eventos:
                if nome == "AlertaTemperatura":
                    self.repo.registrar_alerta({**dados, "status": "ATIVO"})
                elif nome == "AlertaTemperaturaEncerrado":
                    self.repo.encerrar_alerta(dados["alertId"], dados)
            alertas_ativos = sum(len(d.ativas) for d in self.repo.dispositivos())

        metricas.leituras_total.labels(device_id).inc()
        metricas.temperatura.labels(device_id, disp.shipment_id).set(temperatura)
        if umidade is not None:
            metricas.umidade.labels(device_id, disp.shipment_id).set(umidade)
        metricas.alertas_ativos.set(alertas_ativos)

        for nome, dados in eventos:
            self._publicar(nome, dados)
        return [nome for nome, _ in eventos]

    def verificar_offline(self) -> None:
        agora = datetime.now(timezone.utc)
        with self.repo.lock:
            dispositivos = self.repo.dispositivos()
            eventos = [e for d in dispositivos if (e := verificar_offline(d, agora, self.offline_segundos))]
            online = sum(1 for d in dispositivos if d.ultima_recepcao and not d.offline_notificado)
        metricas.dispositivos_online.set(online)
        for nome, dados in eventos:
            self._publicar(nome, dados)

    def localizacao(self, shipment_id: str) -> dict | None:
        with self.repo.lock:
            for leitura in reversed(self.repo.historico(shipment_id, 10_000)):
                if leitura["latitude"] is not None:
                    return {"shipmentId": shipment_id, **leitura}
        return None

    def historico(self, shipment_id: str, limite: int) -> list[dict]:
        with self.repo.lock:
            return self.repo.historico(shipment_id, limite)

    def alertas(self, shipment_id: str | None) -> list[dict]:
        with self.repo.lock:
            return [dict(a) for a in self.repo.alertas(shipment_id)]

    def registrar_sinistro(
        self,
        carga_id: str,
        tipo: str,
        descricao: str,
        latitude: float | None,
        longitude: float | None,
        boletim: str | None,
    ) -> dict:
        """UC10: ocorrencia critica em transito -> SinistroRegistrado para Fleet, Finance, Customer e People."""
        with self.repo.lock:
            carga = self.repo.carga(carga_id)
            viagem_id = carga.viagem_id if carga else None
            if viagem_id is None:
                viagem_id = next(
                    (d.trip_id for d in self.repo.dispositivos() if d.shipment_id == carga_id and d.trip_id), None
                )
            if latitude is None:
                posicao = self.localizacao(carga_id) or {}
                latitude, longitude = posicao.get("latitude"), posicao.get("longitude")
            sinistro = Sinistro(carga_id, tipo.upper(), descricao, latitude, longitude, viagem_id, boletim)
            dados = sinistro.dados()
            self.repo.registrar_sinistro(dados)
        self._publicar("SinistroRegistrado", dados)
        return dados

    def sinistros(self, carga_id: str | None) -> list[dict]:
        with self.repo.lock:
            return [dict(s) for s in self.repo.sinistros(carga_id)]

    def processar_evento_externo(self, msg: dict) -> bool:
        """Trata um evento de outro modulo. Devolve False se foi ignorado (repetido ou nao interessa).

        Envelope ou payload invalido levanta EventoInvalido (a mensagem vai para a DLQ).
        """
        msg = ler_envelope(msg)
        event_type, event_id = msg["eventType"], msg["eventId"]
        tratador = self._tratadores.get(event_type)
        if tratador is None:
            return False
        with self.repo.lock:
            if self.repo.evento_ja_processado(event_id):
                return False
            cargas = tratador(msg["payload"], msg["occurredAt"])
            self.repo.marcar_evento_processado(event_id)
        metricas.eventos_consumidos_total.labels(msg["producer"], event_type).inc()
        for carga in cargas:
            log.info(
                event_type,
                extra={"evento": event_type, "eventId": event_id, "cargaId": carga.carga_id, "status": carga.status},
            )
        return True

    def _carga(self, carga_id: str) -> Carga:
        return self.repo.carga(carga_id) or Carga(carga_id)

    def _carga_recebida_no_cd(self, p: dict, quando: str) -> list[Carga]:
        exigir(p, "cargaId")
        carga = self._carga(p["cargaId"])
        carga.receber_no_cd(p.get("pedidoId"), p.get("cdId"), quando)
        self.repo.salvar_carga(carga)
        return [carga]

    def _carga_expedida(self, p: dict, quando: str) -> list[Carga]:
        exigir(p, "cargaId")
        carga = self._carga(p["cargaId"])
        carga.expedir(p.get("pedidoId"), p.get("cdId"), p.get("manifestoId"), p.get("volumes"), quando)
        self.repo.salvar_carga(carga)
        return [carga]

    def _viagem_iniciada(self, p: dict, quando: str) -> list[Carga]:
        exigir(p, "viagemId", "cargas")
        motorista = p.get("motoristaId") or self.repo.motorista_da_viagem(p["viagemId"])
        cargas = []
        for carga_id in ids_das_cargas(p["cargas"]):
            carga = self._carga(carga_id)
            carga.iniciar_viagem(p["viagemId"], p.get("veiculoId"), motorista, p.get("previsaoChegadaAt"), quando)
            self.repo.salvar_carga(carga)
            cargas.append(carga)
            # Sensores ja vinculados a carga passam a publicar alertas com a viagem e o veiculo.
            for disp in self.repo.dispositivos():
                if disp.shipment_id == carga_id:
                    disp.trip_id = p["viagemId"]
                    disp.vehicle_id = p.get("veiculoId") or disp.vehicle_id
        return cargas

    def _motorista_escalado(self, p: dict, _quando: str) -> list[Carga]:
        exigir(p, "viagemId", "motoristaId")
        self.repo.registrar_motorista(p["viagemId"], p["motoristaId"])
        cargas = self.repo.cargas_da_viagem(p["viagemId"])
        for carga in cargas:
            carga.motorista_id = p["motoristaId"]
        return cargas

    def rastreamento_do_pedido(self, pedido_id: str) -> dict | None:
        """Visao do cliente final: status resumido e linha do tempo das cargas do pedido."""
        with self.repo.lock:
            cargas = self.repo.cargas_do_pedido(pedido_id)
            if not cargas:
                return None
            eventos = []
            excecao = False
            for c in cargas:
                if c.recebida_em:
                    eventos.append(_evento(c.recebida_em, "Carga recebida no centro de distribuicao", c.cd_id))
                if c.expedida_em:
                    eventos.append(_evento(c.expedida_em, "Carga expedida do centro de distribuicao", c.cd_id))
                if c.viagem_iniciada_em:
                    eventos.append(_evento(c.viagem_iniciada_em, "Em transito", c.veiculo_id))
                for a in self.repo.alertas(c.carga_id):
                    excecao = excecao or a["status"] == "ATIVO"
                    texto = f"Condicao fora do padrao: {a['tipo']} ({a['valor']})"
                    eventos.append(_evento(a["inicioViolacao"], texto, _posicao(a)))
                for s in self.repo.sinistros(c.carga_id):
                    excecao = True
                    eventos.append(_evento(s["registradoEm"], f"Sinistro registrado: {s['tipoSinistro']}", _posicao(s)))
        if excecao:
            status = "EXCEPTION"
        elif any(c.status == EM_TRANSITO for c in cargas):
            status = "IN_TRANSIT"
        else:
            status = "PICKED_UP"
        return {"orderId": pedido_id, "status": status, "events": sorted(eventos, key=lambda e: e["timestamp"])}

    def status_carga(self, carga_id: str) -> dict | None:
        with self.repo.lock:
            carga = self.repo.carga(carga_id)
            return carga.para_dict() if carga else None


def _evento(quando: str, descricao: str, local: str | None) -> dict:
    evento = {"timestamp": quando, "description": descricao}
    if local:
        evento["location"] = local
    return evento


def _posicao(dados: dict) -> str | None:
    if dados.get("latitude") is None:
        return None
    return f"{dados['latitude']:.4f},{dados['longitude']:.4f}"
