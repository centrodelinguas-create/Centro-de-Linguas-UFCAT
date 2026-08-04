"""
core/relatorios.py

Funções de geração de relatórios.
Toda função recebe uma Session aberta pelo chamador.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from database.models import FrequenciaAluno, Matricula, Pagamento, Turma


def relatorio_frequencia_turma(sessao: Session, turma_id: int) -> list[dict]:
    """Resumo de frequência por aluno matriculado na turma.

    Retorna lista de dicts com: aluno, total_aulas, presentes, ausentes,
    justificados, percentual_presenca (float ou None se sem registros).
    """
    matriculas = list(
        sessao.scalars(
            select(Matricula)
            .options(selectinload(Matricula.aluno))
            .where(Matricula.turma_id == turma_id, Matricula.status == "ativa")
            .order_by(Matricula.id)
        )
    )
    if not matriculas:
        return []

    matricula_ids = [m.id for m in matriculas]

    # Conta situações agrupadas por matrícula em uma só query
    stmt = (
        select(
            FrequenciaAluno.matricula_id,
            FrequenciaAluno.situacao,
            func.count().label("qtd"),
        )
        .where(FrequenciaAluno.matricula_id.in_(matricula_ids))
        .group_by(FrequenciaAluno.matricula_id, FrequenciaAluno.situacao)
    )
    contagens: dict[int, dict[str, int]] = {}
    for matricula_id, situacao, qtd in sessao.execute(stmt):
        contagens.setdefault(matricula_id, {})[situacao] = qtd

    result = []
    for m in matriculas:
        c = contagens.get(m.id, {})
        presentes = c.get("presente", 0)
        ausentes = c.get("ausente", 0)
        justificados = c.get("justificado", 0)
        total = presentes + ausentes + justificados
        percentual = round(presentes / total * 100, 1) if total > 0 else None
        result.append({
            "aluno": m.aluno.nome if m.aluno else f"Aluno #{m.aluno_id}",
            "total_aulas": total,
            "presentes": presentes,
            "ausentes": ausentes,
            "justificados": justificados,
            "percentual_presenca": percentual,
        })
    return result


def relatorio_pagamentos(
    sessao: Session,
    status: str | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> list[dict]:
    """Lista de pagamentos com contexto de aluno e turma, filtrada por status e período."""
    stmt = (
        select(Pagamento)
        .options(
            selectinload(Pagamento.matricula).selectinload(Matricula.aluno),
            selectinload(Pagamento.matricula).selectinload(Matricula.turma).selectinload(Turma.curso),
        )
        .order_by(Pagamento.vencimento.desc(), Pagamento.id.desc())
    )
    if status:
        stmt = stmt.where(Pagamento.status == status)
    if data_inicio:
        stmt = stmt.where(Pagamento.vencimento >= data_inicio)
    if data_fim:
        stmt = stmt.where(Pagamento.vencimento <= data_fim)

    result = []
    for p in sessao.scalars(stmt):
        mat = p.matricula
        aluno_nome = mat.aluno.nome if mat and mat.aluno else "?"
        turma_desc = "?"
        if mat and mat.turma and mat.turma.curso:
            turma_desc = f"{mat.turma.curso.idioma} — {mat.turma.curso.nivel}"
        result.append({
            "id": p.id,
            "aluno": aluno_nome,
            "turma": turma_desc,
            "referencia": p.referencia or "—",
            "valor": float(p.valor),
            "vencimento": p.vencimento,
            "data_pagamento": p.data_pagamento,
            "forma_pagamento": p.forma_pagamento or "—",
            "status": p.status,
        })
    return result


def resumo_financeiro(
    sessao: Session,
    data_inicio: date | None = None,
    data_fim: date | None = None,
) -> dict[str, float]:
    """Totais agrupados por status de pagamento para o período."""
    stmt = (
        select(Pagamento.status, func.sum(Pagamento.valor))
        .group_by(Pagamento.status)
    )
    if data_inicio:
        stmt = stmt.where(Pagamento.vencimento >= data_inicio)
    if data_fim:
        stmt = stmt.where(Pagamento.vencimento <= data_fim)

    totais = {status: float(total or 0) for status, total in sessao.execute(stmt)}
    return {
        "pago": totais.get("pago", 0.0),
        "pendente": totais.get("pendente", 0.0),
        "atrasado": totais.get("atrasado", 0.0),
    }


def listar_turmas_com_contexto(sessao: Session, professor_id: int | None = None) -> list[dict]:
    """Turmas disponíveis para o relatório; professor_id filtra apenas as próprias turmas."""
    stmt = (
        select(Turma)
        .options(selectinload(Turma.curso), selectinload(Turma.professor))
        .order_by(Turma.id)
    )
    if professor_id:
        stmt = stmt.where(Turma.professor_id == professor_id)
    result = []
    for t in sessao.scalars(stmt):
        if not t.curso or not t.professor:
            continue
        result.append({
            "id": t.id,
            "label": f"{t.curso.idioma} — {t.curso.nivel}  ·  Prof. {t.professor.nome}"
                     + (f"  ·  {t.dias_horario}" if t.dias_horario else ""),
        })
    return result
