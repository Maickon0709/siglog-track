"""UC10: sinistro (dominio + API)."""

import pytest

from src.domain.sinistro import Sinistro, SinistroInvalido


def test_tipo_invalido():
    with pytest.raises(SinistroInvalido):
        Sinistro("CRG-1", "FURACAO", "descricao")


def test_roubo_exige_boletim():
    with pytest.raises(SinistroInvalido):
        Sinistro("CRG-1", "ROUBO", "carga levada")
    assert Sinistro("CRG-1", "ROUBO", "carga levada", boletim_ocorrencia="BO-1").dados()["boletimOcorrencia"]


def test_sinistro_usa_ultima_posicao_e_viagem_do_sensor(ctx, enviar):
    client, pub = ctx
    enviar(client, 5.0, latitude=-8.05, longitude=-34.9)
    r = client.post(
        "/incidents", json={"cargaId": "EXP-001", "tipoSinistro": "acidente", "descricao": "Tombamento na BR-101"}
    )
    assert r.status_code == 201
    corpo = r.json()
    assert corpo["tipoSinistro"] == "ACIDENTE" and corpo["viagemId"] == "VIA-1"
    assert (corpo["latitude"], corpo["longitude"]) == (-8.05, -34.9)
    assert pub.mensagens[-1]["eventType"] == "SinistroRegistrado"
    assert client.get("/incidents", params={"cargaId": "EXP-001"}).json()[0]["sinistroId"] == corpo["sinistroId"]


def test_sinistro_invalido_na_api(ctx):
    client, _ = ctx
    r = client.post("/incidents", json={"cargaId": "EXP-001", "tipoSinistro": "ROUBO", "descricao": "sem BO aqui"})
    assert r.status_code == 422
