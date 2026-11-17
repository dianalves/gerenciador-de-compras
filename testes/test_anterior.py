"""Passo 4: "O anterior acabou?" ao importar uma nota."""
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from compras.banco.modelos import Base
from compras.estoque import servico as estoque
from compras.nota.esquema import ItemNota, NotaFiscal
from compras.reposicao import servico as reposicao
from compras.reposicao.anterior import anterior_acabou
from compras.servicos.importar import salvar_nota


def _nota(chave, data, *itens):
    return NotaFiscal(
        estabelecimento_nome="MERCADO", estabelecimento_cnpj="11111111000111",
        data_emissao=data, chave_acesso=chave,
        valor_total=sum(Decimal(str(t)) for *_, t in itens),
        itens=[ItemNota(descricao=d, quantidade=Decimal(str(q)), unidade="UN", categoria="mercearia",
                        valor_unitario=Decimal(str(t)) / Decimal(str(q)), valor_total=Decimal(str(t)))
               for d, q, t in itens])


@pytest.fixture
def sessao():
    motor = create_engine("sqlite://")
    Base.metadata.create_all(motor)
    with sessionmaker(bind=motor)() as s:
        reposicao.configurar_casa(s, adultos=2)
        reposicao.criar_essencial(s, "Arroz", [], 30, quantidade=Decimal("5"), unidade="KG")
        yield s


def _tem(sessao):
    return {i.nome: i.quantidade for i in estoque.saldo(sessao)}


def test_essencial_pergunta_pelo_tipo_mesmo_com_outra_marca(sessao):
    salvar_nota(sessao, _nota("1" * 44, "2026-10-01T10:00", ("ARROZ CAMIL 5KG", 1, 29.90)))
    compra = salvar_nota(sessao, _nota("2" * 44, "2026-11-05T10:00", ("ARROZ TIO JOAO 5KG", 1, 31.90)))

    assert [p.nome for p in compra.perguntas_acabou] == ["Arroz"]
    pergunta = compra.perguntas_acabou[0]
    assert pergunta.resumo == "1 un ARROZ CAMIL 5 kg"

    # "Acabou": sai só o Camil antigo, fica o Tio João novo
    assert anterior_acabou(sessao, pergunta.itens, compra.id) == 1
    assert _tem(sessao) == {"ARROZ TIO JOAO 5 kg": Decimal("1")}
    # a data do "acabou" é a da nota: vira a referência da previsão
    arroz = {p.nome: p for p in reposicao.prever(sessao, date(2026, 11, 5))}["Arroz"]
    assert arroz.desde == date(2026, 11, 5) and arroz.registrado == Decimal("5.000")


def test_mesmo_produto_soma_e_so_tira_o_antigo(sessao):
    salvar_nota(sessao, _nota("1" * 44, "2026-10-01T10:00", ("SABAO OMO 1KG", 2, 39.80)))
    compra = salvar_nota(sessao, _nota("2" * 44, "2026-11-05T10:00", ("SABAO OMO 1KG", 1, 19.90)))
    pergunta = compra.perguntas_acabou[0]
    assert pergunta.itens[0].quantidade == 2 and _tem(sessao)["SABAO OMO 1 kg"] == 3
    anterior_acabou(sessao, pergunta.itens, compra.id)
    assert _tem(sessao)["SABAO OMO 1 kg"] == 1


def test_sem_nada_no_estoque_nao_pergunta(sessao):
    compra = salvar_nota(sessao, _nota("1" * 44, "2026-10-01T10:00", ("ARROZ CAMIL 5KG", 1, 29.90)))
    assert compra.perguntas_acabou == []
    estoque.acabou(sessao, estoque.saldo(sessao)[0].produto_id)
    compra = salvar_nota(sessao, _nota("2" * 44, "2026-11-05T10:00", ("ARROZ CAMIL 5KG", 1, 29.90)))
    assert compra.perguntas_acabou == []  # já tinha marcado "Acabou"
