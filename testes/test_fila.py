"""Fila de notas: escanear fora de casa e consultar a SEFAZ depois, uma por vez."""
from datetime import datetime, timedelta

import pytest

pytest.importorskip("fastapi")

from test_api import HTML, LINK, cliente  # noqa: E402,F401

CHAVE = "35261112345678000199650010000012341000123456"
OUTRO = LINK.replace("1000123456|", "1000999999|")


def test_escanear_poe_na_fila_uma_vez(cliente):  # noqa: F811
    r = cliente.post("/fila", json={"link": LINK})
    assert r.status_code == 201
    assert r.json()["nova"] is True and r.json()["nota"]["chave"] == CHAVE

    # Escanear a mesma nota de novo não duplica.
    r = cliente.post("/fila", json={"link": LINK})
    assert r.json()["nova"] is False
    assert len(cliente.get("/fila").json()["notas"]) == 1


def test_qr_sem_chave_e_recusado(cliente):  # noqa: F811
    r = cliente.post("/fila", json={"link": "https://www.nfce.fazenda.sp.gov.br/?p=123"})
    assert r.status_code == 422


def test_nota_ja_cadastrada_nao_entra_na_fila(cliente):  # noqa: F811
    assert cliente.post("/notas/sefaz", json={"html": HTML, "link": LINK}).json()["salva"]
    r = cliente.post("/fila", json={"link": LINK})
    assert r.status_code == 409
    assert r.json()["estabelecimento"] == "SUPERMERCADO TESTE LTDA"


def test_importar_tira_da_fila(cliente):  # noqa: F811
    nota = cliente.post("/fila", json={"link": LINK}).json()["nota"]
    assert cliente.post(f"/fila/{nota['id']}/tentativa").status_code == 200
    assert cliente.post("/notas/sefaz", json={"html": HTML, "link": LINK}).json()["salva"]
    assert cliente.get("/fila").json()["notas"] == []


def test_intervalo_entre_consultas(cliente):  # noqa: F811
    a = cliente.post("/fila", json={"link": LINK}).json()["nota"]
    b = cliente.post("/fila", json={"link": OUTRO}).json()["nota"]
    assert cliente.get("/fila").json()["liberada_em"] is None  # nada consultado ainda

    assert cliente.post(f"/fila/{a['id']}/tentativa").status_code == 200
    fila = cliente.get("/fila").json()
    liberada = datetime.fromisoformat(fila["liberada_em"])
    assert liberada > datetime.now() + timedelta(minutes=fila["intervalo_minutos"] - 1)

    # A segunda consulta seguida é barrada (é o que faz a SEFAZ bloquear o IP).
    r = cliente.post(f"/fila/{b['id']}/tentativa")
    assert r.status_code == 429
    # A nota que falhou continua na fila, com a tentativa contada.
    notas = {n["id"]: n for n in cliente.get("/fila").json()["notas"]}
    assert notas[a["id"]]["tentativas"] == 1 and notas[b["id"]]["tentativas"] == 0


def test_tirar_da_fila(cliente):  # noqa: F811
    nota = cliente.post("/fila", json={"link": LINK}).json()["nota"]
    assert cliente.delete(f"/fila/{nota['id']}").status_code == 204
    assert cliente.delete(f"/fila/{nota['id']}").status_code == 404


def test_intervalo_vale_mesmo_depois_de_importar(cliente):  # noqa: F811
    a = cliente.post("/fila", json={"link": LINK}).json()["nota"]
    b = cliente.post("/fila", json={"link": OUTRO}).json()["nota"]
    cliente.post(f"/fila/{a['id']}/tentativa")
    assert cliente.post("/notas/sefaz", json={"html": HTML, "link": LINK}).json()["salva"]
    # A nota importada saiu da fila, mas a próxima ainda espera o intervalo.
    assert [n["id"] for n in cliente.get("/fila").json()["notas"]] == [b["id"]]
    assert cliente.post(f"/fila/{b['id']}/tentativa").status_code == 429
