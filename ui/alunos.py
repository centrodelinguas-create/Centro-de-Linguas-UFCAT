"""
ui/alunos.py

Tela de gestão de alunos — busca/edição e cadastro em abas separadas.
"""

from __future__ import annotations

from datetime import date

import streamlit as st

from core.cadastros import (
    atualizar_aluno,
    buscar_aluno,
    criar_aluno,
    excluir_aluno,
    listar_alunos,
)
from core.texto import bate_busca_pessoa, normaliza_busca
from database.conexao import Session
from ui.componentes import busca_com_selecao, seletor_abas
from ui.icones import icone_md, ponto_status

_STATUS_LABEL = {
    "ativo": "Ativo",
    "trancado": "Trancado",
    "concluido": "Concluído",
    "desistente": "Desistente",
}
_STATUS_COR = {
    "ativo": "verde",
    "trancado": "amarelo",
    "concluido": "azul",
    "desistente": "vermelho",
}


def _status_icone(status: str) -> str:
    return ponto_status(_STATUS_COR.get(status, "cinza"))


_FILTRO_PARA_STATUS = {
    "Todos": None,
    "Ativo": "ativo",
    "Trancado": "trancado",
    "Concluído": "concluido",
    "Desistente": "desistente",
}
_SITUACAO_MATERIAL_OPCOES = ["", "Entregue", "Pendente", "Devolvido", "Não se aplica"]


def mostrar() -> None:
    st.title("Alunos")

    aba = seletor_abas(
        {
            "buscar": f"{icone_md('search')}  Buscar Alunos",
            "cadastrar": f"{icone_md('user_plus')}  Cadastrar Novo Aluno",
        },
        key="aba_alunos",
    )

    if aba == "buscar":
        _tab_buscar()
    else:
        _tab_cadastrar()


# ─── ABA: BUSCAR ─────────────────────────────────────────────────────────────

def _tab_buscar() -> None:
    acao = st.session_state.get("acao_aluno", "")
    aluno_id = st.session_state.get("aluno_id")

    # ── Confirmação de exclusão ──────────────────────────────────────────────
    if acao == "excluir" and aluno_id:
        _confirmar_exclusao(aluno_id)
        st.divider()

    # ── Formulário de edição (aparece acima da lista) ────────────────────────
    if acao == "editar" and aluno_id:
        st.subheader("Editar aluno")
        with Session() as sessao:
            aluno = buscar_aluno(sessao, aluno_id)
            if aluno is None:
                st.error("Aluno não encontrado.")
                _limpar_acao()
                return
            dados = {
                "nome": aluno.nome,
                "nascimento": aluno.nascimento,
                "nome_contratante": aluno.nome_contratante or "",
                "rg_contratante": aluno.rg_contratante or "",
                "cpf_contratante": aluno.cpf_contratante or "",
                "endereco_contratante": aluno.endereco_contratante or "",
                "cidade_estado_contratante": aluno.cidade_estado_contratante or "",
                "telefone_contratante": aluno.telefone_contratante or "",
                "email_contratante": aluno.email_contratante or "",
                "situacao_material": aluno.situacao_material or "",
                "status": aluno.status,
            }
        _formulario(dados, modo="editar", aluno_id=aluno_id)
        st.divider()

    # ── Filtros e lista ──────────────────────────────────────────────────────
    col1, col2, col3 = st.columns([3, 1, 1])
    filtro = col2.selectbox("Status", list(_FILTRO_PARA_STATUS.keys()))
    ordem = col3.selectbox("Ordenar por", ["Nome (A-Z)", "Nome (Z-A)"])

    def _busca_alunos_lista(termo: str) -> list[tuple[str, int]]:
        with Session() as sessao:
            resultados = [
                a for a in listar_alunos(sessao, status=_FILTRO_PARA_STATUS[filtro])
                if bate_busca_pessoa(termo, a.nome, a.cpf_contratante)
            ]
        resultados.sort(key=lambda a: normaliza_busca(a.nome))
        return [(a.nome, a.id) for a in resultados[:25]]

    with col1:
        aluno_selecionado_id = busca_com_selecao(
            _busca_alunos_lista,
            key="busca_alunos_lista_sel",
            placeholder="Nome do aluno...",
            label="Buscar por nome",
        )

    if aluno_selecionado_id:
        st.session_state["acao_aluno"] = "editar"
        st.session_state["aluno_id"] = aluno_selecionado_id
        st.session_state.pop("_busca_alunos_lista_sel_id", None)
        st.session_state.pop("_busca_alunos_lista_sel_nome", None)
        st.session_state.pop("busca_alunos_lista_sel_sb", None)
        st.rerun()

    with Session() as sessao:
        alunos = listar_alunos(sessao, status=_FILTRO_PARA_STATUS[filtro])
        snapshot = []
        for a in alunos:
            turmas_ativas = []
            for m in a.matriculas:
                if m.status == "ativa" and m.turma and m.turma.curso:
                    desc = f"{m.turma.curso.idioma} — {m.turma.curso.nivel}"
                    if m.turma.dias_horario:
                        desc += f" · {m.turma.dias_horario}"
                    turmas_ativas.append(desc)
            turmas_str = " | ".join(turmas_ativas) if turmas_ativas else "—"

            snapshot.append({
                "id": a.id,
                "nome": a.nome,
                "nascimento": a.nascimento,
                "nome_contratante": a.nome_contratante or "—",
                "cpf_contratante": a.cpf_contratante or "—",
                "telefone_contratante": a.telefone_contratante or "—",
                "email_contratante": a.email_contratante or "—",
                "endereco_contratante": a.endereco_contratante or "—",
                "cidade_estado_contratante": a.cidade_estado_contratante or "—",
                "rg_contratante": a.rg_contratante or "—",
                "situacao_material": a.situacao_material or "—",
                "status": a.status,
                "turmas": turmas_str,
            })

    snapshot.sort(key=lambda a: normaliza_busca(a["nome"]), reverse=(ordem == "Nome (Z-A)"))

    st.caption(f"{len(snapshot)} aluno(s) encontrado(s)")

    if snapshot:
        for aluno in snapshot:
            icone = _status_icone(aluno["status"])
            label = _STATUS_LABEL.get(aluno["status"], aluno["status"])
            contratante = aluno["nome_contratante"]
            titulo = f"{icone} **{aluno['nome']}**"
            if aluno["turmas"] != "—":
                titulo += f"  ·  {aluno['turmas']}"
            titulo += f"  ·  {label}"
            with st.expander(titulo):
                if aluno["turmas"] != "—":
                    st.markdown(f"**Turma(s) ativa(s):** {aluno['turmas']}")
                    st.divider()
                c1, c2 = st.columns(2)
                c1.markdown(f"**Contratante:** {contratante}")
                c2.markdown(f"**CPF:** {aluno['cpf_contratante']}")
                c1.markdown(f"**RG:** {aluno['rg_contratante']}")
                c2.markdown(f"**Telefone:** {aluno['telefone_contratante']}")
                c1.markdown(f"**E-mail:** {aluno['email_contratante']}")
                c2.markdown(f"**Cidade/Estado:** {aluno['cidade_estado_contratante']}")
                c1.markdown(f"**Endereço:** {aluno['endereco_contratante']}")
                nasc = aluno["nascimento"].strftime("%d/%m/%Y") if aluno["nascimento"] else "—"
                c2.markdown(f"**Nascimento:** {nasc}")
                c1.markdown(f"**Material:** {aluno['situacao_material']}")
                c2.markdown(f"**Status:** {label}")
                bt1, bt2, _ = st.columns([1, 1, 5])
                if bt1.button("Editar", key=f"bt_editar_{aluno['id']}"):
                    st.session_state["acao_aluno"] = "editar"
                    st.session_state["aluno_id"] = aluno["id"]
                    st.rerun()
                if bt2.button("Excluir", key=f"bt_excluir_{aluno['id']}"):
                    st.session_state["acao_aluno"] = "excluir"
                    st.session_state["aluno_id"] = aluno["id"]
                    st.rerun()
    else:
        st.info("Nenhum aluno encontrado.")


# ─── ABA: CADASTRAR ──────────────────────────────────────────────────────────

def _tab_cadastrar() -> None:
    st.subheader("Cadastrar novo aluno")
    _formulario({}, modo="novo")


# ─── SHARED ──────────────────────────────────────────────────────────────────

def _confirmar_exclusao(aluno_id: int) -> None:
    with Session() as sessao:
        aluno = buscar_aluno(sessao, aluno_id)
        nome = aluno.nome if aluno else f"id={aluno_id}"

    st.warning(f"Tem certeza que deseja excluir **{nome}**? Esta ação não pode ser desfeita.")
    c1, c2, _ = st.columns([1, 1, 5])
    if c1.button("Confirmar exclusão", type="primary", key="bt_confirmar_exclusao"):
        with Session() as sessao:
            excluir_aluno(sessao, aluno_id)
        st.success("Aluno excluído com sucesso.")
        _limpar_acao()
        st.rerun()
    if c2.button("Cancelar", key="bt_cancelar_exclusao"):
        _limpar_acao()
        st.rerun()


def _formulario(dados: dict, modo: str, aluno_id: int | None = None) -> None:
    form_key = f"form_aluno_{modo}_{aluno_id or 'novo'}"
    with st.form(form_key, clear_on_submit=(modo == "novo")):

        # ── Contratante ─────────────────────────────────────────────────────
        st.markdown("#### Contratante")
        st.caption("Quem assina o contrato. Pode ser o próprio aluno (se adulto) ou o responsável legal.")

        nome_contratante = st.text_input(
            "Nome do contratante", value=dados.get("nome_contratante", "")
        )
        col1, col2 = st.columns(2)
        cpf_contratante = col1.text_input(
            "CPF", value=dados.get("cpf_contratante", ""), placeholder="000.000.000-00"
        )
        rg_contratante = col2.text_input(
            "RG", value=dados.get("rg_contratante", "")
        )
        endereco_contratante = st.text_input(
            "Endereço", value=dados.get("endereco_contratante", "")
        )
        col3, col4 = st.columns(2)
        cidade_estado_contratante = col3.text_input(
            "Cidade/Estado", value=dados.get("cidade_estado_contratante", "")
        )
        telefone_contratante = col4.text_input(
            "Telefone", value=dados.get("telefone_contratante", "")
        )
        email_contratante = st.text_input(
            "E-mail", value=dados.get("email_contratante", "")
        )

        st.divider()

        # ── Pessoa Beneficiada ───────────────────────────────────────────────
        st.markdown("#### Pessoa Beneficiada")
        st.caption("O aluno que irá frequentar as aulas.")

        nome = st.text_input("Nome do aluno *", value=dados.get("nome", ""))
        nascimento = st.date_input(
            "Data de nascimento",
            value=dados.get("nascimento"),
            min_value=date(1900, 1, 1),
            max_value=date.today(),
            format="DD/MM/YYYY",
        )

        st.divider()

        # ── Material didático ────────────────────────────────────────────────
        st.markdown("#### Material Didático")

        opcoes_mat = _SITUACAO_MATERIAL_OPCOES
        situacao_atual = dados.get("situacao_material", "") or ""
        idx_mat = opcoes_mat.index(situacao_atual) if situacao_atual in opcoes_mat else 0
        situacao_material = st.selectbox(
            "Situação do Material",
            opcoes_mat,
            index=idx_mat,
            format_func=lambda s: s if s else "— Selecione —",
        )

        # ── Status (só na edição) ────────────────────────────────────────────
        status = None
        if modo == "editar":
            st.divider()
            st.markdown("#### Status")
            opcoes_status = list(_STATUS_LABEL.keys())
            status = st.selectbox(
                "Status do aluno",
                opcoes_status,
                index=opcoes_status.index(dados.get("status", "ativo")),
                format_func=lambda s: _STATUS_LABEL[s],
            )

        bt_col1, bt_col2, _ = st.columns([1, 1, 4])
        salvar = bt_col1.form_submit_button(
            "Salvar" if modo == "editar" else "Cadastrar", type="primary"
        )
        cancelar = bt_col2.form_submit_button("Cancelar") if modo == "editar" else False

    if cancelar:
        _limpar_acao()
        st.rerun()

    if salvar:
        if not nome.strip():
            st.error("O nome do aluno é obrigatório.")
            return

        campos = {
            "nome": nome.strip(),
            "nascimento": nascimento,
            "nome_contratante": nome_contratante.strip() or None,
            "rg_contratante": rg_contratante.strip() or None,
            "cpf_contratante": cpf_contratante.strip() or None,
            "endereco_contratante": endereco_contratante.strip() or None,
            "cidade_estado_contratante": cidade_estado_contratante.strip() or None,
            "telefone_contratante": telefone_contratante.strip() or None,
            "email_contratante": email_contratante.strip() or None,
            "situacao_material": situacao_material or None,
        }

        if modo == "novo":
            with Session() as sessao:
                criar_aluno(sessao, **campos)
            st.success(f"Aluno **{nome.strip()}** cadastrado com sucesso!")
            st.rerun()
        else:
            campos["status"] = status
            with Session() as sessao:
                atualizar_aluno(sessao, aluno_id, **campos)
            _limpar_acao()
            st.success(f"Aluno **{nome.strip()}** atualizado com sucesso!")
            st.rerun()


def _limpar_acao() -> None:
    st.session_state.pop("acao_aluno", None)
    st.session_state.pop("aluno_id", None)
