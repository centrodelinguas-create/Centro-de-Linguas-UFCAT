"""
ui/cursos_turmas.py

Tela de gestão de Cursos e Turmas.
Abas: Cursos, Turmas.
"""

from __future__ import annotations

from decimal import Decimal

import streamlit as st

from core.cadastros import (
    atualizar_curso,
    atualizar_turma,
    buscar_curso,
    buscar_turma,
    criar_curso,
    criar_turma,
    excluir_curso,
    excluir_turma,
    listar_cursos,
    listar_professores,
    listar_turmas,
)
from database.conexao import Session
from ui.componentes import seletor_abas
from ui.icones import icone_md


def mostrar() -> None:
    st.title("Cursos e Turmas")
    aba = seletor_abas(
        {"cursos": f"{icone_md('book_open')}  Cursos", "turmas": f"{icone_md('presentation')}  Turmas"},
        key="aba_cursos_turmas",
    )
    if aba == "cursos":
        _tab_cursos()
    else:
        _tab_turmas()


# ─── ABA CURSOS ──────────────────────────────────────────────────────────────

def _tab_cursos() -> None:
    acao = st.session_state.get("acao_curso", "")
    curso_id = st.session_state.get("curso_id_edicao")

    if acao == "excluir" and curso_id:
        _confirmar_del_curso(curso_id)
        st.divider()

    with Session() as s:
        snapshot = [
            {
                "id": c.id,
                "idioma": c.idioma,
                "nivel": c.nivel,
                "carga_horaria": c.carga_horaria,
                "mensalidade": float(c.mensalidade),
            }
            for c in listar_cursos(s)
        ]

    st.caption(f"{len(snapshot)} curso(s) cadastrado(s)")

    for c in snapshot:
        with st.expander(f"**{c['idioma']} — {c['nivel']}**"):
            col1, col2, col3 = st.columns(3)
            col1.write(f"**Carga horária:** {c['carga_horaria'] or '—'} h")
            col2.write(f"**Mensalidade:** R$ {c['mensalidade']:.2f}")
            col3.write(f"**ID:** {c['id']}")
            b1, b2, _ = st.columns([1, 1, 5])
            if b1.button("Editar", key=f"edt_c_{c['id']}"):
                st.session_state.update(acao_curso="editar", curso_id_edicao=c["id"])
                st.rerun()
            if b2.button("Excluir", key=f"del_c_{c['id']}"):
                st.session_state.update(acao_curso="excluir", curso_id_edicao=c["id"])
                st.rerun()

    st.divider()

    if acao == "editar" and curso_id:
        st.subheader("Editar curso")
        with Session() as s:
            c = buscar_curso(s, curso_id)
            dados = (
                {
                    "idioma": c.idioma,
                    "nivel": c.nivel,
                    "carga_horaria": c.carga_horaria,
                    "mensalidade": float(c.mensalidade),
                }
                if c
                else {}
            )
        _form_curso(dados, modo="editar", curso_id=curso_id)
    else:
        st.subheader("Cadastrar novo curso")
        _form_curso({}, modo="novo")


def _confirmar_del_curso(curso_id: int) -> None:
    with Session() as s:
        c = buscar_curso(s, curso_id)
        nome = f"{c.idioma} — {c.nivel}" if c else f"id={curso_id}"
    st.warning(f"Excluir **{nome}**? Cursos com turmas vinculadas não podem ser excluídos.")
    b1, b2, _ = st.columns([1, 1, 5])
    if b1.button("Confirmar exclusão", type="primary", key="conf_del_curso"):
        try:
            with Session() as s:
                excluir_curso(s, curso_id)
            st.success("Curso excluído.")
            _limpar("curso")
            st.rerun()
        except Exception:
            st.error("Não foi possível excluir: este curso possui turmas vinculadas.")
            _limpar("curso")
    if b2.button("Cancelar", key="canc_del_curso"):
        _limpar("curso")
        st.rerun()


def _form_curso(dados: dict, modo: str, curso_id: int | None = None) -> None:
    with st.form(f"form_curso_{modo}_{curso_id or 'novo'}", clear_on_submit=(modo == "novo")):
        col1, col2 = st.columns(2)
        idioma = col1.text_input("Idioma *", value=dados.get("idioma", ""), placeholder="Inglês, Espanhol...")
        nivel = col2.text_input("Nível *", value=dados.get("nivel", ""), placeholder="A1, A2, B1, Básico...")
        col3, col4 = st.columns(2)
        carga = col3.number_input(
            "Carga horária (h)", value=int(dados.get("carga_horaria") or 0), min_value=0, step=1
        )
        mensalidade = col4.number_input(
            "Mensalidade (R$)", value=float(dados.get("mensalidade", 0.0)), min_value=0.0, step=10.0, format="%.2f"
        )
        b1, b2, _ = st.columns([1, 1, 4])
        salvar = b1.form_submit_button("Salvar" if modo == "editar" else "Cadastrar", type="primary")
        cancelar = b2.form_submit_button("Cancelar") if modo == "editar" else False

    if cancelar:
        _limpar("curso")
        st.rerun()
    if salvar:
        if not idioma.strip() or not nivel.strip():
            st.error("Idioma e Nível são obrigatórios.")
            return
        campos = {
            "idioma": idioma.strip(),
            "nivel": nivel.strip(),
            "carga_horaria": int(carga) if carga else None,
            "mensalidade": Decimal(str(mensalidade)),
        }
        if modo == "novo":
            with Session() as s:
                criar_curso(s, **campos)
            st.success(f"Curso **{idioma.strip()} — {nivel.strip()}** cadastrado.")
            st.rerun()
        else:
            with Session() as s:
                atualizar_curso(s, curso_id, **campos)
            _limpar("curso")
            st.success("Curso atualizado.")
            st.rerun()


# ─── ABA TURMAS ──────────────────────────────────────────────────────────────

def _tab_turmas() -> None:
    with Session() as s:
        snapshot_cursos = [
            {"id": c.id, "label": f"{c.idioma} — {c.nivel}"}
            for c in listar_cursos(s)
        ]
        snapshot_profs = [
            {"id": p.id, "nome": p.nome}
            for p in listar_professores(s)
        ]

    if not snapshot_cursos:
        st.info("Cadastre pelo menos um **Curso** (aba Cursos) antes de criar turmas.")
        return
    if not snapshot_profs:
        st.info("Cadastre pelo menos um **Professor** (menu Funcionários) antes de criar turmas.")
        return

    acao = st.session_state.get("acao_turma", "")
    turma_id = st.session_state.get("turma_id_edicao")

    if acao == "excluir" and turma_id:
        _confirmar_del_turma(turma_id)
        st.divider()

    opcoes_filtro = ["Todos"] + [c["label"] for c in snapshot_cursos]
    filtro_label = st.selectbox("Filtrar por curso", opcoes_filtro, key="filtro_turma")
    filtro_curso_id = None
    if filtro_label != "Todos":
        filtro_curso_id = next(c["id"] for c in snapshot_cursos if c["label"] == filtro_label)

    with Session() as s:
        cursos_map = {c["id"]: c["label"] for c in snapshot_cursos}
        profs_map = {p["id"]: p["nome"] for p in snapshot_profs}
        snapshot_turmas = [
            {
                "id": t.id,
                "curso_id": t.curso_id,
                "professor_id": t.professor_id,
                "curso": cursos_map.get(t.curso_id, "?"),
                "professor": profs_map.get(t.professor_id, "—"),
                "dias_horario": t.dias_horario or "—",
                "sala": t.sala or "—",
                "vagas": t.vagas,
                "inicio": t.inicio,
                "fim": t.fim,
            }
            for t in listar_turmas(s, curso_id=filtro_curso_id)
        ]

    st.caption(f"{len(snapshot_turmas)} turma(s)")

    for t in snapshot_turmas:
        header = f"**{t['curso']}**  ·  Prof. {t['professor']}  ·  {t['dias_horario']}"
        with st.expander(header):
            col1, col2, col3 = st.columns(3)
            col1.write(f"**Sala:** {t['sala']}")
            col2.write(f"**Vagas:** {t['vagas'] or '—'}")
            periodo = f"{t['inicio'].strftime('%d/%m/%Y') if t['inicio'] else '?'}  →  {t['fim'].strftime('%d/%m/%Y') if t['fim'] else '?'}"
            col3.write(f"**Período:** {periodo}")
            b1, b2, _ = st.columns([1, 1, 5])
            if b1.button("Editar", key=f"edt_t_{t['id']}"):
                st.session_state.update(acao_turma="editar", turma_id_edicao=t["id"])
                st.rerun()
            if b2.button("Excluir", key=f"del_t_{t['id']}"):
                st.session_state.update(acao_turma="excluir", turma_id_edicao=t["id"])
                st.rerun()

    st.divider()

    if acao == "editar" and turma_id:
        st.subheader("Editar turma")
        with Session() as s:
            t = buscar_turma(s, turma_id)
            dados = (
                {
                    "curso_id": t.curso_id,
                    "professor_id": t.professor_id,
                    "dias_horario": t.dias_horario or "",
                    "sala": t.sala or "",
                    "inicio": t.inicio,
                    "fim": t.fim,
                    "vagas": t.vagas,
                }
                if t
                else {}
            )
        _form_turma(dados, snapshot_cursos, snapshot_profs, modo="editar", turma_id=turma_id)
    else:
        st.subheader("Cadastrar nova turma")
        _form_turma({}, snapshot_cursos, snapshot_profs, modo="novo")


def _confirmar_del_turma(turma_id: int) -> None:
    with Session() as s:
        t = buscar_turma(s, turma_id)
        desc = f"turma id={turma_id}" if not t else f"turma #{t.id}"
    st.warning(f"Excluir **{desc}**? Turmas com matrículas ou frequências vinculadas não podem ser excluídas.")
    b1, b2, _ = st.columns([1, 1, 5])
    if b1.button("Confirmar exclusão", type="primary", key="conf_del_turma"):
        try:
            with Session() as s:
                excluir_turma(s, turma_id)
            st.success("Turma excluída.")
            _limpar("turma")
            st.rerun()
        except Exception:
            st.error("Não foi possível excluir: esta turma possui matrículas ou frequências vinculadas.")
            _limpar("turma")
    if b2.button("Cancelar", key="canc_del_turma"):
        _limpar("turma")
        st.rerun()


def _form_turma(
    dados: dict,
    cursos: list[dict],
    professores: list[dict],
    modo: str,
    turma_id: int | None = None,
) -> None:
    curso_labels = [c["label"] for c in cursos]
    prof_labels = [p["nome"] for p in professores]

    curso_idx = 0
    if dados.get("curso_id"):
        idxs = [i for i, c in enumerate(cursos) if c["id"] == dados["curso_id"]]
        if idxs:
            curso_idx = idxs[0]

    prof_idx = 0
    if dados.get("professor_id"):
        idxs = [i for i, p in enumerate(professores) if p["id"] == dados["professor_id"]]
        if idxs:
            prof_idx = idxs[0]

    with st.form(f"form_turma_{modo}_{turma_id or 'novo'}", clear_on_submit=(modo == "novo")):
        col1, col2 = st.columns(2)
        curso_sel = col1.selectbox("Curso *", curso_labels, index=curso_idx)
        prof_sel = col2.selectbox("Professor *", prof_labels, index=prof_idx)
        col3, col4 = st.columns(2)
        dias = col3.text_input("Dias / Horário", value=dados.get("dias_horario", ""), placeholder="Seg/Qua 19h")
        sala = col4.text_input("Sala", value=dados.get("sala", ""))
        col5, col6, col7 = st.columns(3)
        inicio = col5.date_input("Início", value=dados.get("inicio"), format="DD/MM/YYYY")
        fim = col6.date_input("Fim", value=dados.get("fim"), format="DD/MM/YYYY")
        vagas = col7.number_input("Vagas", value=int(dados.get("vagas") or 0), min_value=0, step=1)

        b1, b2, _ = st.columns([1, 1, 4])
        salvar = b1.form_submit_button("Salvar" if modo == "editar" else "Cadastrar", type="primary")
        cancelar = b2.form_submit_button("Cancelar") if modo == "editar" else False

    if cancelar:
        _limpar("turma")
        st.rerun()
    if salvar:
        curso_id_sel = next(c["id"] for c in cursos if c["label"] == curso_sel)
        prof_id_sel = next(p["id"] for p in professores if p["nome"] == prof_sel)
        campos = {
            "curso_id": curso_id_sel,
            "professor_id": prof_id_sel,
            "dias_horario": dias.strip() or None,
            "sala": sala.strip() or None,
            "inicio": inicio,
            "fim": fim,
            "vagas": int(vagas) if vagas else None,
        }
        if modo == "novo":
            with Session() as s:
                criar_turma(s, **campos)
            st.success("Turma cadastrada com sucesso!")
            st.rerun()
        else:
            with Session() as s:
                atualizar_turma(s, turma_id, **campos)
            _limpar("turma")
            st.success("Turma atualizada.")
            st.rerun()


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _limpar(entidade: str) -> None:
    st.session_state.pop(f"acao_{entidade}", None)
    st.session_state.pop(f"{entidade}_id_edicao", None)
