"""Passo 4: "O anterior acabou?" ao importar uma nota.

Comprou um item que ainda aparecia no estoque? Pergunta se o anterior acabou. Se sim, sai só
a quantidade antiga, com a data da nota (o dia em que o anterior acabou): o melhor sinal para
aprender o ritmo real da casa.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from compras.banco.modelos import Compra, Essencial, MovimentoEstoque, Produto
from compras.estoque.servico import saldo
from compras.reposicao.servico import produto_e_do_essencial


@dataclass
class ItemAnterior:
    produto_id: int
    nome: str
    unidade: str
    quantidade: Decimal


@dataclass
class PerguntaAcabou:
    nome: str  # "Arroz" (essencial) ou o nome do produto
    itens: list[ItemAnterior] = field(default_factory=list)

    @property
    def resumo(self) -> str:
        def qtd(i: ItemAnterior) -> str:
            numero = f"{i.quantidade.normalize():f}".replace(".", ",")
            return f"{numero} {i.unidade.lower()} {i.nome}"
        return ", ".join(qtd(i) for i in self.itens)


def perguntas_ao_comprar(sessao: Session, produtos: list[Produto]) -> list[PerguntaAcabou]:
    """Chamar ANTES de a compra entrar no estoque: o que já tinha de cada item comprado."""
    em_casa = [(i, sessao.get(Produto, i.produto_id)) for i in saldo(sessao)]
    if not em_casa:
        return []
    essenciais = sessao.scalars(select(Essencial).where(Essencial.ativo.is_(True))).all()

    perguntas: dict[str, PerguntaAcabou] = {}
    for comprado in {p.id: p for p in produtos}.values():
        essencial = next((e for e in essenciais if produto_e_do_essencial(comprado, e)), None)
        if essencial is not None:  # pelo tipo: tinha arroz Camil, comprou Tio João
            chave, nome = f"e{essencial.id}", essencial.nome
            anteriores = [(i, p) for i, p in em_casa if produto_e_do_essencial(p, essencial)]
        else:  # pelo mesmo produto
            chave, nome = f"p{comprado.id}", comprado.nome
            anteriores = [(i, p) for i, p in em_casa if p.id == comprado.id]
        if anteriores and chave not in perguntas:
            perguntas[chave] = PerguntaAcabou(nome, [
                ItemAnterior(p.id, p.nome, i.unidade, i.quantidade) for i, p in anteriores])
    return list(perguntas.values())


def anterior_acabou(sessao: Session, itens: list[ItemAnterior],
                    compra_id: Optional[int] = None) -> int:
    """Tira do estoque só a quantidade antiga. A data é a da nota (quando o anterior acabou)."""
    from compras.estoque.servico import saldo as saldo_atual

    data: Optional[datetime] = None
    if compra_id is not None:
        compra = sessao.get(Compra, compra_id)
        data = compra.data_emissao if compra else None
    atuais = {(i.produto_id, i.unidade): i.quantidade for i in saldo_atual(sessao)}

    registrados = 0
    for item in itens:
        tem = atuais.get((item.produto_id, item.unidade), Decimal("0"))
        tirar = min(item.quantidade, tem)  # nunca deixa negativo
        if tirar <= 0:
            continue
        movimento = MovimentoEstoque(produto_id=item.produto_id, quantidade=-tirar,
                                     unidade=item.unidade, tipo="acabou", compra_id=compra_id)
        if data is not None:
            movimento.criado_em = data
        sessao.add(movimento)
        registrados += 1
    sessao.commit()
    return registrados
