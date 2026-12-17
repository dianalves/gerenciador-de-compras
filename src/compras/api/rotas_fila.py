"""Fila de notas: escaneia em qualquer lugar, consulta a SEFAZ depois, uma por vez."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from compras.api.dependencias import obter_sessao
from compras.api.esquemas import EntradaFila, EntradaFilaResultado, FilaSaida, NotaFilaSaida
from compras.servicos import fila

roteador = APIRouter(prefix="/fila", tags=["fila de notas"])


def _saida(n) -> NotaFilaSaida:
    return NotaFilaSaida(id=n.id, chave=n.chave, link=n.link, tentativas=n.tentativas,
                         ultima_tentativa=n.ultima_tentativa, criada_em=n.criada_em)


@roteador.get("", response_model=FilaSaida, summary="Notas esperando a consulta na SEFAZ")
def ver(sessao: Session = Depends(obter_sessao)):
    return FilaSaida(notas=[_saida(n) for n in fila.listar(sessao)],
                     liberada_em=fila.liberada_em(sessao),
                     intervalo_minutos=int(fila.intervalo().total_seconds() // 60))


@roteador.post("", response_model=EntradaFilaResultado, status_code=201,
               summary="Põe a nota lida do QR na fila (recusa nota já cadastrada)")
def adicionar(entrada: EntradaFila, sessao: Session = Depends(obter_sessao)):
    try:
        nota, nova = fila.adicionar(sessao, entrada.link)
    except fila.LinkSemChave as erro:
        raise HTTPException(422, str(erro))
    except fila.JaImportada as erro:
        c = erro.compra
        return JSONResponse(status_code=409, content={
            "detail": str(erro), "compra_id": c.id,
            "estabelecimento": c.estabelecimento.nome,
            "data_emissao": c.data_emissao.isoformat() if c.data_emissao else None,
            "valor_total": str(c.valor_total), "quantidade_itens": len(c.itens)})
    return EntradaFilaResultado(nota=_saida(nota), nova=nova, liberada_em=fila.liberada_em(sessao))


@roteador.post("/{nota_id}/tentativa", response_model=NotaFilaSaida,
               summary="Avisa que o app vai abrir a SEFAZ para essa nota (conta o intervalo)")
def tentativa(nota_id: int, sessao: Session = Depends(obter_sessao)):
    liberada = fila.liberada_em(sessao)
    if liberada:
        raise HTTPException(429, f"Espere até {liberada:%H:%M} para consultar a SEFAZ de novo.")
    try:
        return _saida(fila.registrar_tentativa(sessao, nota_id))
    except LookupError as erro:
        raise HTTPException(404, str(erro))


@roteador.delete("/{nota_id}", status_code=204, summary="Tira a nota da fila")
def remover(nota_id: int, sessao: Session = Depends(obter_sessao)):
    try:
        fila.remover(sessao, nota_id)
    except LookupError as erro:
        raise HTTPException(404, str(erro))
