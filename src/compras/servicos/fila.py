"""Fila de notas para consultar na SEFAZ.

O QR code pode ser lido em qualquer lugar (no mercado, nos dados móveis), mas a consulta na
SEFAZ só funciona bem no Wi-Fi de casa e uma nota por vez: o firewall dela bloqueia o IP por
30–60 min quando vê consultas em sequência. A fila guarda as notas e controla o intervalo.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from compras.banco.modelos import Compra, NotaNaFila
from compras.config import obter_configuracao
from compras.sefaz.qrcode import chave_do_link


class LinkSemChave(ValueError):
    pass


class JaImportada(Exception):
    def __init__(self, compra: Compra):
        super().__init__(f"Essa nota já está cadastrada (compra #{compra.id}).")
        self.compra = compra


def intervalo() -> timedelta:
    return timedelta(minutes=obter_configuracao().sefaz_intervalo_minutos)


def adicionar(sessao: Session, link: str) -> tuple[NotaNaFila, bool]:
    """Põe a nota na fila. Devolve (nota, nova?). Nota já importada não entra."""
    chave = chave_do_link(link)
    if not chave:
        raise LinkSemChave("Não encontrei a chave de acesso (44 dígitos) nesse QR code.")
    compra = sessao.scalar(select(Compra).where(Compra.chave_acesso == chave))
    if compra:
        raise JaImportada(compra)
    existente = sessao.scalar(select(NotaNaFila).where(NotaNaFila.chave == chave))
    if existente and not existente.importada:
        return existente, False
    if existente:  # importada e depois apagada pelo usuário: volta para a fila
        existente.importada = False
        sessao.commit()
        return existente, True
    nota = NotaNaFila(chave=chave, link=link, tentativas=0, importada=False)
    sessao.add(nota)
    sessao.commit()
    return nota, True


def listar(sessao: Session) -> list[NotaNaFila]:
    return list(sessao.scalars(select(NotaNaFila).where(NotaNaFila.importada.is_(False))
                               .order_by(NotaNaFila.criada_em, NotaNaFila.id)))


def liberada_em(sessao: Session, agora: datetime | None = None) -> datetime | None:
    """Quando a próxima consulta pode ser feita; None = pode agora."""
    agora = agora or datetime.now()
    # Só horários gravados pelo Python (o banco no Docker grava em UTC; misturar daria +3 h).
    ultima = sessao.scalar(select(func.max(NotaNaFila.ultima_tentativa)))
    if ultima is None:
        return None
    liberada = ultima + intervalo()
    return liberada if liberada > agora else None


def registrar_tentativa(sessao: Session, nota_id: int, agora: datetime | None = None) -> NotaNaFila:
    nota = sessao.get(NotaNaFila, nota_id)
    if nota is None:
        raise LookupError(f"Nota {nota_id} não está na fila.")
    nota.tentativas += 1
    nota.ultima_tentativa = agora or datetime.now()
    sessao.commit()
    return nota


def remover(sessao: Session, nota_id: int) -> None:
    nota = sessao.get(NotaNaFila, nota_id)
    if nota is None or nota.importada:
        raise LookupError(f"Nota {nota_id} não está na fila.")
    sessao.delete(nota)
    sessao.commit()


def tirar_importada(sessao: Session, chave: str | None) -> None:
    """Chamado ao salvar a compra: a nota sai da fila (sem commit; quem salva faz)."""
    if not chave:
        return
    nota = sessao.scalar(select(NotaNaFila).where(NotaNaFila.chave == chave))
    if nota:
        nota.importada = True
