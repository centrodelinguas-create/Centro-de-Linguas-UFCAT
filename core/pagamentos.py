"""
core/pagamentos.py

Regras de negócio de pagamentos.
Toda função recebe uma Session aberta pelo chamador.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from database.models import Matricula, Pagamento, Turma

STATUSES_VALIDOS = {"pago", "pendente", "atrasado"}

# Carrega matrícula → aluno e matrícula → turma → curso junto com o pagamento,
# evitando uma query extra por pagamento (N+1) quando a UI acessa
# pg.matricula.aluno / pg.matricula.turma.curso numa listagem.
_RELACOES_PAGAMENTO = (
    selectinload(Pagamento.matricula).selectinload(Matricula.aluno),
    selectinload(Pagamento.matricula).selectinload(Matricula.turma).selectinload(Turma.curso),
)


def gerar_pagamento(
    sessao: Session,
    matricula_id: int,
    referencia: str,
    valor: Decimal,
    vencimento: date,
    forma_pagamento: str | None = None,
) -> Pagamento:
    """Cria um novo registro de pagamento para uma matrícula."""
    matricula = sessao.get(Matricula, matricula_id)
    if matricula is None:
        raise ValueError(f"Matrícula id={matricula_id} não encontrada.")
    if matricula.status != "ativa":
        raise ValueError("Só é possível gerar pagamentos para matrículas ativas.")

    pagamento = Pagamento(
        matricula_id=matricula_id,
        referencia=referencia,
        valor=valor,
        vencimento=vencimento,
        forma_pagamento=forma_pagamento,
        status="pendente",
    )
    sessao.add(pagamento)
    sessao.commit()
    sessao.refresh(pagamento)
    return pagamento


def listar_pagamentos(
    sessao: Session,
    matricula_id: int | None = None,
    status: str | None = None,
) -> list[Pagamento]:
    stmt = select(Pagamento).options(*_RELACOES_PAGAMENTO).order_by(Pagamento.vencimento.desc(), Pagamento.id.desc())
    if matricula_id:
        stmt = stmt.where(Pagamento.matricula_id == matricula_id)
    if status:
        stmt = stmt.where(Pagamento.status == status)
    return list(sessao.scalars(stmt))


def buscar_pagamento(sessao: Session, pagamento_id: int) -> Pagamento | None:
    return sessao.get(Pagamento, pagamento_id, options=_RELACOES_PAGAMENTO)


def registrar_baixa(
    sessao: Session,
    pagamento_id: int,
    data_pagamento: date,
    forma_pagamento: str,
) -> Pagamento:
    """Registra o recebimento de um pagamento (baixa)."""
    pagamento = sessao.get(Pagamento, pagamento_id)
    if pagamento is None:
        raise ValueError(f"Pagamento id={pagamento_id} não encontrado.")
    if pagamento.status == "pago":
        raise ValueError("Este pagamento já foi baixado.")

    pagamento.data_pagamento = data_pagamento
    pagamento.forma_pagamento = forma_pagamento
    pagamento.status = "pago"
    sessao.commit()
    sessao.refresh(pagamento)
    return pagamento


def cancelar_baixa(sessao: Session, pagamento_id: int) -> Pagamento:
    """Desfaz a baixa de um pagamento, voltando para pendente ou atrasado."""
    pagamento = sessao.get(Pagamento, pagamento_id)
    if pagamento is None:
        raise ValueError(f"Pagamento id={pagamento_id} não encontrado.")
    if pagamento.status != "pago":
        raise ValueError("Este pagamento não está marcado como pago.")

    pagamento.data_pagamento = None
    pagamento.forma_pagamento = None
    hoje = date.today()
    pagamento.status = "atrasado" if (pagamento.vencimento and pagamento.vencimento < hoje) else "pendente"
    sessao.commit()
    sessao.refresh(pagamento)
    return pagamento


def atualizar_pagamento(sessao: Session, pagamento_id: int, **campos) -> Pagamento:
    pagamento = sessao.get(Pagamento, pagamento_id)
    if pagamento is None:
        raise ValueError(f"Pagamento id={pagamento_id} não encontrado.")
    campos_permitidos = {
        "referencia", "valor", "vencimento", "forma_pagamento", "data_pagamento", "status",
    }
    for campo, valor in campos.items():
        if campo not in campos_permitidos:
            raise ValueError(f"Campo '{campo}' não pode ser alterado por esta função.")
        if campo == "status" and valor not in STATUSES_VALIDOS:
            raise ValueError(f"Status '{valor}' inválido. Use: {STATUSES_VALIDOS}")
        setattr(pagamento, campo, valor)
    sessao.commit()
    sessao.refresh(pagamento)
    return pagamento


def excluir_pagamento(sessao: Session, pagamento_id: int) -> None:
    pagamento = sessao.get(Pagamento, pagamento_id)
    if pagamento is None:
        raise ValueError(f"Pagamento id={pagamento_id} não encontrado.")
    sessao.delete(pagamento)
    sessao.commit()


def atualizar_status_atraso(sessao: Session) -> int:
    """Marca como 'atrasado' todo pagamento pendente com vencimento anterior a hoje.

    Retorna a quantidade de registros atualizados.
    """
    hoje = date.today()
    pendentes = sessao.scalars(
        select(Pagamento).where(
            Pagamento.status == "pendente",
            Pagamento.vencimento < hoje,
        )
    ).all()
    for p in pendentes:
        p.status = "atrasado"
    sessao.commit()
    return len(pendentes)
