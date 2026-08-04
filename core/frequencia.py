"""
core/frequencia.py

Regras de negócio de frequência de alunos e professores.
Toda função recebe uma Session aberta pelo chamador.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from database.models import FrequenciaAluno, FrequenciaProfessor, Matricula

SITUACOES_ALUNO = {"presente", "ausente", "justificado"}
SITUACOES_PROFESSOR = {"dada", "cancelada"}


def listar_matriculas_ativas_turma(sessao: Session, turma_id: int) -> list[Matricula]:
    stmt = (
        select(Matricula)
        .options(selectinload(Matricula.aluno))
        .where(Matricula.turma_id == turma_id, Matricula.status == "ativa")
        .order_by(Matricula.id)
    )
    return list(sessao.scalars(stmt))


def buscar_frequencias_alunos_turma(
    sessao: Session, turma_id: int, data_aula: date
) -> dict[int, str]:
    """Retorna {matricula_id: situacao} para a turma/data, para pré-popular o formulário."""
    matriculas_ids = [
        m.id for m in listar_matriculas_ativas_turma(sessao, turma_id)
    ]
    if not matriculas_ids:
        return {}
    stmt = select(FrequenciaAluno).where(
        FrequenciaAluno.matricula_id.in_(matriculas_ids),
        FrequenciaAluno.data_aula == data_aula,
    )
    return {fa.matricula_id: fa.situacao for fa in sessao.scalars(stmt)}


def registrar_frequencia_alunos(
    sessao: Session,
    turma_id: int,
    data_aula: date,
    presencas: dict[int, str],
) -> None:
    """Upsert de frequência de alunos para uma turma em uma data.

    presencas = {matricula_id: situacao}
    """
    for matricula_id, situacao in presencas.items():
        if situacao not in SITUACOES_ALUNO:
            raise ValueError(f"Situação '{situacao}' inválida. Use: {SITUACOES_ALUNO}")
        existente = sessao.scalar(
            select(FrequenciaAluno).where(
                FrequenciaAluno.matricula_id == matricula_id,
                FrequenciaAluno.data_aula == data_aula,
            )
        )
        if existente:
            existente.situacao = situacao
        else:
            sessao.add(FrequenciaAluno(
                matricula_id=matricula_id,
                data_aula=data_aula,
                situacao=situacao,
            ))
    sessao.commit()


def registrar_frequencia_professor(
    sessao: Session,
    turma_id: int,
    data_aula: date,
    situacao: str,
) -> FrequenciaProfessor:
    """Upsert de frequência de professor para uma turma em uma data."""
    if situacao not in SITUACOES_PROFESSOR:
        raise ValueError(f"Situação '{situacao}' inválida. Use: {SITUACOES_PROFESSOR}")
    existente = sessao.scalar(
        select(FrequenciaProfessor).where(
            FrequenciaProfessor.turma_id == turma_id,
            FrequenciaProfessor.data_aula == data_aula,
        )
    )
    if existente:
        existente.situacao = situacao
    else:
        existente = FrequenciaProfessor(
            turma_id=turma_id,
            data_aula=data_aula,
            situacao=situacao,
        )
        sessao.add(existente)
    sessao.commit()
    sessao.refresh(existente)
    return existente


def buscar_frequencia_professor(
    sessao: Session, turma_id: int, data_aula: date
) -> FrequenciaProfessor | None:
    return sessao.scalar(
        select(FrequenciaProfessor).where(
            FrequenciaProfessor.turma_id == turma_id,
            FrequenciaProfessor.data_aula == data_aula,
        )
    )


def listar_historico_alunos(
    sessao: Session,
    turma_id: int,
    matricula_id: int | None = None,
) -> list[FrequenciaAluno]:
    matriculas_ids = [
        m.id for m in listar_matriculas_ativas_turma(sessao, turma_id)
    ]
    if not matriculas_ids:
        return []
    stmt = (
        select(FrequenciaAluno)
        .options(selectinload(FrequenciaAluno.matricula).selectinload(Matricula.aluno))
        .where(FrequenciaAluno.matricula_id.in_(matriculas_ids))
        .order_by(FrequenciaAluno.data_aula.desc())
    )
    if matricula_id:
        stmt = stmt.where(FrequenciaAluno.matricula_id == matricula_id)
    return list(sessao.scalars(stmt))


def listar_historico_professor(
    sessao: Session, turma_id: int
) -> list[FrequenciaProfessor]:
    stmt = (
        select(FrequenciaProfessor)
        .where(FrequenciaProfessor.turma_id == turma_id)
        .order_by(FrequenciaProfessor.data_aula.desc())
    )
    return list(sessao.scalars(stmt))
