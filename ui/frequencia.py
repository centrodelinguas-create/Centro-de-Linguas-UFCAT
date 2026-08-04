"""
ui/frequencia.py

Tela de frequência: registrar presença de alunos e aulas de professores.

Permissões aplicadas:
  - Professor: vê e edita apenas as próprias turmas (freq. alunos).
               Vê a própria freq. de professor (somente leitura).
  - Secretário: vê todas as turmas, mas NÃO pode salvar freq. de alunos.
                Pode salvar freq. de professores.
  - Coordenadora: acesso total.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from core.auth import pode
from core.cadastros import listar_turmas
from core.frequencia import (
    buscar_frequencia_professor,
    buscar_frequencias_alunos_turma,
    listar_historico_alunos,
    listar_historico_professor,
    listar_matriculas_ativas_turma,
    registrar_frequencia_alunos,
    registrar_frequencia_professor,
)
from database.conexao import Session
from ui.componentes import seletor_abas
from ui.icones import icone_md

_SITUACAO_ALUNO_OPCOES = ["presente", "ausente", "justificado"]
_SITUACAO_ALUNO_ICONE = {"presente": "✅", "ausente": "❌", "justificado": "📄"}
_SITUACAO_PROF_OPCOES = ["dada", "cancelada"]
_SITUACAO_PROF_ICONE = {"dada": "✅", "cancelada": "❌"}


def mostrar() -> None:
    st.title("Frequência")
    aba = seletor_abas(
        {
            "alunos": f"{icone_md('graduation_cap')}  Frequência de Alunos",
            "professores": f"{icone_md('user_check')}  Frequência de Professores",
        },
        key="aba_frequencia",
    )
    if aba == "alunos":
        _tab_alunos()
    else:
        _tab_professores()


# ─── ABA: FREQUÊNCIA DE ALUNOS ───────────────────────────────────────────────

def _tab_alunos() -> None:
    usuario = st.session_state.get("usuario", {})
    papel = usuario.get("papel", "")
    usuario_id = usuario.get("id")
    pode_editar = pode(papel, "frequencia_alunos_editar") or pode(papel, "frequencia_alunos_propria_editar")

    with Session() as s:
        turmas = listar_turmas(s)
        snapshot_turmas = []
        for t in turmas:
            if not t.curso or not t.professor:
                continue
            # Professor só vê suas próprias turmas
            if papel == "professor" and t.professor_id != usuario_id:
                continue
            snapshot_turmas.append({
                "id": t.id,
                "professor_id": t.professor_id,
                "label": f"{t.curso.idioma} — {t.curso.nivel}  ·  Prof. {t.professor.nome}"
                         + (f"  ·  {t.dias_horario}" if t.dias_horario else ""),
            })

    if not snapshot_turmas:
        if papel == "professor":
            st.info("Você não está vinculado a nenhuma turma.")
        else:
            st.info("Nenhuma turma cadastrada. Cadastre turmas em **Cursos e Turmas** primeiro.")
        return

    col1, col2 = st.columns([2, 1])
    turma_labels = [t["label"] for t in snapshot_turmas]
    turma_idx = col1.selectbox("Turma", range(len(turma_labels)), format_func=lambda i: turma_labels[i], key="freq_aluno_turma")
    data_aula = col2.date_input("Data da aula", value=date.today(), format="DD/MM/YYYY", key="freq_aluno_data")
    turma_sel = snapshot_turmas[turma_idx]

    st.divider()

    with Session() as s:
        matriculas = listar_matriculas_ativas_turma(s, turma_sel["id"])
        if not matriculas:
            st.info("Esta turma não possui alunos com matrícula ativa.")
            _mostrar_historico_alunos(turma_sel["id"])
            return

        freq_existente = buscar_frequencias_alunos_turma(s, turma_sel["id"], data_aula)
        snapshot_alunos = []
        for m in matriculas:
            snapshot_alunos.append({
                "matricula_id": m.id,
                "nome": m.aluno.nome if m.aluno else f"Aluno #{m.aluno_id}",
                "situacao": freq_existente.get(m.id, "presente"),
            })

    df = pd.DataFrame({
        "Aluno": [a["nome"] for a in snapshot_alunos],
        "Situação": [a["situacao"] for a in snapshot_alunos],
    })

    editado = st.data_editor(
        df,
        column_config={
            "Aluno": st.column_config.TextColumn(disabled=True),
            "Situação": st.column_config.SelectboxColumn(
                options=_SITUACAO_ALUNO_OPCOES,
                required=True,
            ),
        },
        disabled=not pode_editar,
        hide_index=True,
        use_container_width=True,
        key=f"freq_editor_{turma_sel['id']}_{data_aula}",
    )

    if not pode_editar:
        st.caption("Você tem permissão somente de visualização para a frequência de alunos.")
    else:
        if st.button("Salvar Frequência", type="primary", key="btn_salvar_freq_alunos"):
            presencas = {
                snapshot_alunos[i]["matricula_id"]: str(editado.at[i, "Situação"])
                for i in range(len(snapshot_alunos))
            }
            try:
                with Session() as s:
                    registrar_frequencia_alunos(s, turma_sel["id"], data_aula, presencas)
                st.success("Frequência salva com sucesso!")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

    _mostrar_historico_alunos(turma_sel["id"])


def _mostrar_historico_alunos(turma_id: int) -> None:
    with Session() as s:
        registros = listar_historico_alunos(s, turma_id)
        if not registros:
            return
        snapshot = []
        for r in registros:
            nome = r.matricula.aluno.nome if r.matricula and r.matricula.aluno else f"#{r.matricula_id}"
            snapshot.append({
                "Data": r.data_aula.strftime("%d/%m/%Y"),
                "Aluno": nome,
                "Situação": f"{_SITUACAO_ALUNO_ICONE.get(r.situacao, '')} {r.situacao}",
            })

    st.divider()
    st.subheader("Histórico de frequência")
    st.dataframe(pd.DataFrame(snapshot), hide_index=True, use_container_width=True)


# ─── ABA: FREQUÊNCIA DE PROFESSORES ──────────────────────────────────────────

def _tab_professores() -> None:
    usuario = st.session_state.get("usuario", {})
    papel = usuario.get("papel", "")
    usuario_id = usuario.get("id")
    pode_editar = pode(papel, "frequencia_professor_editar")

    with Session() as s:
        turmas = listar_turmas(s)
        snapshot_turmas = []
        for t in turmas:
            if not t.curso or not t.professor:
                continue
            # Professor só vê a própria turma
            if papel == "professor" and t.professor_id != usuario_id:
                continue
            snapshot_turmas.append({
                "id": t.id,
                "professor_id": t.professor_id,
                "professor_nome": t.professor.nome,
                "label": f"{t.curso.idioma} — {t.curso.nivel}  ·  Prof. {t.professor.nome}"
                         + (f"  ·  {t.dias_horario}" if t.dias_horario else ""),
            })

    if not snapshot_turmas:
        if papel == "professor":
            st.info("Você não está vinculado a nenhuma turma.")
        else:
            st.info("Nenhuma turma cadastrada. Cadastre turmas em **Cursos e Turmas** primeiro.")
        return

    col1, col2 = st.columns([2, 1])
    turma_labels = [t["label"] for t in snapshot_turmas]
    turma_idx = col1.selectbox("Turma", range(len(turma_labels)), format_func=lambda i: turma_labels[i], key="freq_prof_turma")
    data_aula = col2.date_input("Data da aula", value=date.today(), format="DD/MM/YYYY", key="freq_prof_data")
    turma_sel = snapshot_turmas[turma_idx]

    st.divider()

    with Session() as s:
        existente = buscar_frequencia_professor(s, turma_sel["id"], data_aula)
        situacao_atual = existente.situacao if existente else "dada"

    st.write(f"**Professor:** {turma_sel['professor_nome']}")

    situacao = st.radio(
        "Situação da aula",
        options=_SITUACAO_PROF_OPCOES,
        index=_SITUACAO_PROF_OPCOES.index(situacao_atual),
        format_func=lambda s: f"{_SITUACAO_PROF_ICONE.get(s, '')} {s.capitalize()}",
        horizontal=True,
        disabled=not pode_editar,
        key=f"radio_freq_prof_{turma_sel['id']}_{data_aula}",
    )

    if existente:
        st.caption("Registro já existente — será atualizado ao salvar.")

    if not pode_editar:
        st.caption("Você tem permissão somente de visualização para a frequência de professores.")
    else:
        if st.button("Salvar", type="primary", key="btn_salvar_freq_prof"):
            try:
                with Session() as s:
                    registrar_frequencia_professor(s, turma_sel["id"], data_aula, situacao)
                st.success("Frequência do professor salva com sucesso!")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

    _mostrar_historico_professor(turma_sel["id"])


def _mostrar_historico_professor(turma_id: int) -> None:
    with Session() as s:
        registros = listar_historico_professor(s, turma_id)
        if not registros:
            return
        snapshot = [
            {
                "Data": r.data_aula.strftime("%d/%m/%Y"),
                "Situação": f"{_SITUACAO_PROF_ICONE.get(r.situacao, '')} {r.situacao.capitalize()}",
            }
            for r in registros
        ]

    st.divider()
    st.subheader("Histórico de aulas")
    st.dataframe(pd.DataFrame(snapshot), hide_index=True, use_container_width=True)
