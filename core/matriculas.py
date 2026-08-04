"""
core/matriculas.py

Regras de negócio de matrículas.
Toda função recebe uma Session aberta pelo chamador.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from database.models import Matricula, Turma

# Carrega aluno + turma (e o curso da turma) junto com a matrícula, evitando
# uma query extra por matrícula (N+1) quando a UI acessa m.aluno / m.turma.curso.
_RELACOES_MATRICULA = (
    selectinload(Matricula.aluno),
    selectinload(Matricula.turma).selectinload(Turma.curso),
)

STATUSES_VALIDOS = {"ativa", "cancelada", "concluida"}


def criar_matricula(
    sessao: Session,
    aluno_id: int,
    turma_id: int,
    valor_acordado: Decimal | None = None,
    data: date | None = None,
) -> Matricula:
    # Garante que não há matrícula ativa duplicada
    ja_ativa = sessao.scalar(
        select(func.count())
        .select_from(Matricula)
        .where(
            Matricula.aluno_id == aluno_id,
            Matricula.turma_id == turma_id,
            Matricula.status == "ativa",
        )
    )
    if ja_ativa:
        raise ValueError("Este aluno já possui matrícula ativa nesta turma.")

    # Verifica vagas disponíveis (se a turma tiver limite definido)
    turma = sessao.get(Turma, turma_id)
    if turma and turma.vagas:
        ocupadas = sessao.scalar(
            select(func.count())
            .select_from(Matricula)
            .where(Matricula.turma_id == turma_id, Matricula.status == "ativa")
        )
        if ocupadas >= turma.vagas:
            raise ValueError(f"Turma sem vagas disponíveis (limite: {turma.vagas}).")

    # Valor padrão: mensalidade do curso da turma
    if valor_acordado is None and turma and turma.curso:
        valor_acordado = turma.curso.mensalidade

    matricula = Matricula(
        aluno_id=aluno_id,
        turma_id=turma_id,
        data=data or date.today(),
        valor_acordado=valor_acordado,
    )
    sessao.add(matricula)
    sessao.commit()
    sessao.refresh(matricula)
    return matricula


def listar_matriculas(
    sessao: Session,
    aluno_id: int | None = None,
    turma_id: int | None = None,
    status: str | None = None,
) -> list[Matricula]:
    stmt = select(Matricula).options(*_RELACOES_MATRICULA).order_by(Matricula.data.desc(), Matricula.id.desc())
    if aluno_id:
        stmt = stmt.where(Matricula.aluno_id == aluno_id)
    if turma_id:
        stmt = stmt.where(Matricula.turma_id == turma_id)
    if status:
        stmt = stmt.where(Matricula.status == status)
    return list(sessao.scalars(stmt))


def buscar_matricula(sessao: Session, matricula_id: int) -> Matricula | None:
    return sessao.get(Matricula, matricula_id, options=_RELACOES_MATRICULA)


def atualizar_status_matricula(
    sessao: Session, matricula_id: int, novo_status: str
) -> Matricula:
    if novo_status not in STATUSES_VALIDOS:
        raise ValueError(f"Status '{novo_status}' inválido. Use: {STATUSES_VALIDOS}")
    matricula = sessao.get(Matricula, matricula_id)
    if matricula is None:
        raise ValueError(f"Matrícula id={matricula_id} não encontrada.")
    matricula.status = novo_status
    sessao.commit()
    sessao.refresh(matricula)
    return matricula


def atualizar_valor_matricula(
    sessao: Session, matricula_id: int, novo_valor: Decimal
) -> Matricula:
    matricula = sessao.get(Matricula, matricula_id)
    if matricula is None:
        raise ValueError(f"Matrícula id={matricula_id} não encontrada.")
    matricula.valor_acordado = novo_valor
    sessao.commit()
    sessao.refresh(matricula)
    return matricula


def atualizar_matricula(sessao: Session, matricula_id: int, **campos) -> Matricula:
    matricula = sessao.get(Matricula, matricula_id)
    if matricula is None:
        raise ValueError(f"Matrícula id={matricula_id} não encontrada.")
    campos_permitidos = {"turma_id", "data", "valor_acordado", "status"}
    for campo, valor in campos.items():
        if campo not in campos_permitidos:
            raise ValueError(f"Campo '{campo}' não pode ser alterado por esta função.")
        if campo == "status" and valor not in STATUSES_VALIDOS:
            raise ValueError(f"Status '{valor}' inválido. Use: {STATUSES_VALIDOS}")
        setattr(matricula, campo, valor)
    sessao.commit()
    sessao.refresh(matricula)
    return matricula


def excluir_matricula(sessao: Session, matricula_id: int) -> None:
    matricula = sessao.get(Matricula, matricula_id)
    if matricula is None:
        raise ValueError(f"Matrícula id={matricula_id} não encontrada.")
    sessao.delete(matricula)
    sessao.commit()
