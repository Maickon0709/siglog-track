"""Testes unitarios do rastreamento em tempo real e do geofencing do destino."""

from datetime import datetime, timedelta, timezone

from src.domain.rastreamento import (
    Destino,
    Posicao,
    RotaDaCarga,
    definir_destino,
    distancia_metros,
    processar_posicao,
)

T0 = datetime(2026, 12, 6, 14, 0, tzinfo=timezone.utc)
VINCULO = {"shipmentId": "CRG-001", "tripId": "VGM-001", "vehicleId": "VEI-042"}
# Marco Zero -> Hospital da Restauracao (Recife), cerca de 2,7 km em linha reta
MARCO_ZERO = (-8.0631, -34.8711)
HOSPITAL = (-8.0482, -34.8902)


def andar(rota, pontos, inicio=T0):
    eventos = []
    for i, (lat, lon) in enumerate(pontos):
        eventos += processar_posicao(rota, Posicao(lat, lon, inicio + timedelta(seconds=3 * i)), VINCULO, "CEL-1")
    return eventos


def nomes(eventos):
    return [n for n, _ in eventos]


def test_distancia_entre_dois_pontos_do_recife():
    assert 2600 < distancia_metros(*MARCO_ZERO, *HOSPITAL) < 2800
    assert distancia_metros(*MARCO_ZERO, *MARCO_ZERO) == 0


def test_posicao_gera_posicao_atualizada_com_o_rastreador():
    rota = RotaDaCarga("CRG-001")
    ev = andar(rota, [MARCO_ZERO])
    assert nomes(ev) == ["PosicaoAtualizada"]
    assert ev[0][1] == {**VINCULO, "deviceId": "CEL-1", "latitude": MARCO_ZERO[0], "longitude": MARCO_ZERO[1]}
    assert rota.trajeto[-1].latitude == MARCO_ZERO[0]


def test_sem_destino_nao_ha_chegada():
    rota = RotaDaCarga("CRG-001")
    assert "CargaChegouAoDestino" not in nomes(andar(rota, [MARCO_ZERO, HOSPITAL]))
    assert rota.distancia_ao_destino() is None


def test_chegada_ao_destino_sai_uma_unica_vez():
    rota = RotaDaCarga("CRG-001")
    definir_destino(rota, Destino(*HOSPITAL, raio_metros=200, nome="Hospital"))
    perto = (HOSPITAL[0] + 0.0005, HOSPITAL[1])  # ~55 m
    ev = andar(rota, [MARCO_ZERO, perto, HOSPITAL, perto])
    assert nomes(ev).count("CargaChegouAoDestino") == 1
    chegada = next(d for n, d in ev if n == "CargaChegouAoDestino")
    assert chegada["destino"] == "Hospital" and chegada["distanciaMetros"] <= 200
    assert rota.chegou_em == T0 + timedelta(seconds=3)


def test_novo_destino_volta_a_monitorar_a_chegada():
    rota = RotaDaCarga("CRG-001")
    definir_destino(rota, Destino(*MARCO_ZERO))
    andar(rota, [MARCO_ZERO])
    assert rota.chegou_em is not None
    definir_destino(rota, Destino(*HOSPITAL))
    assert rota.chegou_em is None
    assert 2600 < rota.distancia_ao_destino() < 2800


def test_posicao_do_rastreador_vale_por_dois_minutos():
    rota = RotaDaCarga("CRG-001")
    andar(rota, [MARCO_ZERO])
    assert rota.posicao_recente(T0 + timedelta(seconds=60)) is not None
    assert rota.posicao_recente(T0 + timedelta(seconds=180)) is None
    assert RotaDaCarga("X").posicao_recente(T0) is None


def test_trajeto_guarda_so_as_ultimas_posicoes():
    rota = RotaDaCarga("CRG-001")
    for i in range(5):
        processar_posicao(rota, Posicao(-8.0 - i / 1000, -34.9, T0), VINCULO, "CEL-1", trajeto_max=3)
    assert len(rota.trajeto) == 3
    assert rota.trajeto[-1].latitude == -8.004
