"""
ui/pagamentos.py

Tela de pagamentos: lista com baixa e formulário de novo pagamento.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import streamlit as st

from core.auth import verificar_senha_usuario
from core.cadastros import buscar_aluno, listar_alunos
from core.matriculas import listar_matriculas
from core.pagamentos import (
    atualizar_pagamento,
    atualizar_status_atraso,
    buscar_pagamento,
    cancelar_baixa,
    excluir_pagamento,
    gerar_pagamento,
    listar_pagamentos,
    registrar_baixa,
)
from core.texto import bate_busca_pessoa, normaliza_busca
from database.conexao import Session
from ui.componentes import aviso_perigo_sonoro, busca_com_selecao, seletor_abas
from ui.icones import cor_status, icone_md, ponto_status

_STATUS_LABEL = {"pago": "Pago", "pendente": "Pendente", "atrasado": "Atrasado"}


def _status_icone(status: str) -> str:
    if status == "pago":
        return icone_md("circle_check", cor=cor_status("verde"))
    cores = {"pendente": "amarelo", "atrasado": "vermelho"}
    return ponto_status(cores.get(status, "cinza"))
_FILTRO_STATUS = {
    "Todos": None,
    "Pendentes": "pendente",
    "Atrasados": "atrasado",
    "Pagos": "pago",
}
_FORMAS_PAGAMENTO = ["Dinheiro", "PIX", "Cartão de débito", "Cartão de crédito", "Transferência", "Boleto"]


def _busca_alunos_ativos(termo: str) -> list[tuple[str, int]]:
    """Sugestões para o Novo Pagamento: só alunos ativos, retornando (nome, id)."""
    return _busca_alunos(termo, apenas_ativos=True)


def _busca_alunos_lista(termo: str) -> list[tuple[str, int]]:
    """Sugestões para a Lista de Pagamentos: qualquer aluno (ativo ou não)."""
    return _busca_alunos(termo, apenas_ativos=False)


def _busca_alunos(termo: str, *, apenas_ativos: bool) -> list[tuple[str, int]]:
    with Session() as s:
        resultados = [
            a for a in listar_alunos(s, status="ativo" if apenas_ativos else None)
            if bate_busca_pessoa(termo, a.nome, a.cpf_contratante)
        ]
    resultados.sort(key=lambda a: normaliza_busca(a.nome))
    return [(a.nome, a.id) for a in resultados[:25]]


def mostrar() -> None:
    st.title("Pagamentos")

    # Atualiza atrasos automaticamente ao entrar na tela
    with Session() as s:
        atualizados = atualizar_status_atraso(s)
    if atualizados:
        st.toast(f"{atualizados} pagamento(s) marcado(s) como atrasado(s).")

    aba = seletor_abas(
        {
            "lista": f"{icone_md('receipt')}  Lista de Pagamentos",
            "novo": f"{icone_md('credit_card')}  Novo Pagamento",
        },
        key="aba_pagamentos",
    )
    if aba == "lista":
        _tab_lista()
    else:
        _tab_novo()


# ─── ABA: LISTA ──────────────────────────────────────────────────────────────

def _tab_lista() -> None:
    acao = st.session_state.get("acao_pagamento", "")
    pagamento_id_acao = st.session_state.get("pagamento_id_acao")

    if acao == "editar" and pagamento_id_acao:
        _form_editar_pagamento(pagamento_id_acao)
        st.divider()

    if acao == "excluir" and pagamento_id_acao:
        _confirmar_exclusao_pagamento(pagamento_id_acao)
        st.divider()

    col1, col2, col3 = st.columns([3, 1, 1])
    filtro_status = col2.selectbox("Status", list(_FILTRO_STATUS.keys()))
    col3.write("")
    col3.write("")
    with col1:
        aluno_filtro_id = busca_com_selecao(
            _busca_alunos_lista,
            key="busca_pgto_lista_sel",
            placeholder="Digite o nome ou CPF do aluno...",
            label="Buscar aluno por nome ou CPF",
        )

    with Session() as s:
        pagamentos = listar_pagamentos(s, status=_FILTRO_STATUS[filtro_status])
        snapshot = []
        for pg in pagamentos:
            mat = pg.matricula
            if not mat or not mat.aluno:
                continue
            if aluno_filtro_id and mat.aluno_id != aluno_filtro_id:
                continue
            aluno_nome = mat.aluno.nome
            turma_desc = "?"
            if mat.turma and mat.turma.curso:
                turma_desc = f"{mat.turma.curso.idioma} — {mat.turma.curso.nivel}"
            snapshot.append({
                "id": pg.id,
                "aluno_nome": aluno_nome,
                "turma_desc": turma_desc,
                "referencia": pg.referencia or "—",
                "valor": float(pg.valor),
                "vencimento": pg.vencimento,
                "data_pagamento": pg.data_pagamento,
                "forma_pagamento": pg.forma_pagamento or "",
                "status": pg.status,
            })

    st.caption(f"{len(snapshot)} pagamento(s) encontrado(s)")
    if not snapshot:
        st.info("Nenhum pagamento encontrado.")
        return

    for pg in snapshot:
        icone = _status_icone(pg["status"])
        label = _STATUS_LABEL.get(pg["status"], pg["status"])
        venc_str = pg["vencimento"].strftime("%d/%m/%Y") if pg["vencimento"] else "—"
        header = f"{icone} **{pg['aluno_nome']}**  ·  {pg['turma_desc']}  ·  {pg['referencia']}  ·  R$ {pg['valor']:.2f}  ·  {label}"
        with st.expander(header, expanded=bool(aluno_filtro_id)):
            c1, c2, c3 = st.columns(3)
            c1.write(f"**Vencimento:** {venc_str}")
            c2.write(f"**Valor:** R$ {pg['valor']:.2f}")
            c3.write(f"**ID:** {pg['id']}")

            if pg["status"] == "pago":
                pago_str = pg["data_pagamento"].strftime("%d/%m/%Y") if pg["data_pagamento"] else "—"
                st.write(f"**Pago em:** {pago_str}  ·  **Forma:** {pg['forma_pagamento']}")
                if st.button("Desfazer baixa", key=f"cancelar_baixa_{pg['id']}"):
                    with Session() as s:
                        cancelar_baixa(s, pg["id"])
                    st.warning("Baixa desfeita.")
                    st.rerun()
            else:
                st.write("**Registrar recebimento:**")
                bc1, bc2, bc3 = st.columns([1, 1.5, 1])
                data_pgto = bc1.date_input(
                    "Data do pagamento",
                    value=date.today(),
                    format="DD/MM/YYYY",
                    key=f"data_pgto_{pg['id']}",
                )
                forma = bc2.selectbox(
                    "Forma de pagamento",
                    _FORMAS_PAGAMENTO,
                    key=f"forma_{pg['id']}",
                )
                bc3.write("")
                bc3.write("")
                if bc3.button("Dar baixa", type="primary", key=f"baixa_{pg['id']}"):
                    with Session() as s:
                        registrar_baixa(s, pg["id"], data_pgto, forma)
                    st.success("Pagamento registrado.")
                    st.rerun()

            st.divider()
            bt_edit, bt_del, _ = st.columns([1, 1, 4])
            if bt_edit.button(f"{icone_md('pencil')}  Editar", key=f"editar_pgto_{pg['id']}"):
                st.session_state.update(acao_pagamento="editar", pagamento_id_acao=pg["id"])
                st.rerun()
            if bt_del.button(f"{icone_md('trash_2')}  Excluir", key=f"excluir_pgto_{pg['id']}"):
                st.session_state.update(acao_pagamento="excluir", pagamento_id_acao=pg["id"])
                st.rerun()


def _limpar_acao_pagamento() -> None:
    st.session_state.pop("acao_pagamento", None)
    st.session_state.pop("pagamento_id_acao", None)


def _form_editar_pagamento(pagamento_id: int) -> None:
    with Session() as s:
        pg = buscar_pagamento(s, pagamento_id)
        if pg is None:
            st.error("Pagamento não encontrado.")
            _limpar_acao_pagamento()
            return
        aluno_nome = pg.matricula.aluno.nome if pg.matricula and pg.matricula.aluno else "?"
        dados = {
            "referencia": pg.referencia or "",
            "valor": float(pg.valor),
            "vencimento": pg.vencimento,
            "forma_pagamento": pg.forma_pagamento or "",
            "data_pagamento": pg.data_pagamento,
            "status": pg.status,
        }

    st.subheader(f"{icone_md('pencil')}  Editar pagamento — {aluno_nome}")

    status_opcoes = list(_STATUS_LABEL.keys())
    formas_opcoes = [""] + _FORMAS_PAGAMENTO
    forma_idx = formas_opcoes.index(dados["forma_pagamento"]) if dados["forma_pagamento"] in formas_opcoes else 0

    with st.form(f"form_editar_pagamento_{pagamento_id}"):
        referencia = st.text_input("Referência (mês/competência)", value=dados["referencia"])
        col1, col2 = st.columns(2)
        valor = col1.number_input(
            "Valor (R$)", value=dados["valor"], min_value=0.0, step=10.0, format="%.2f"
        )
        vencimento = col2.date_input("Vencimento", value=dados["vencimento"], format="DD/MM/YYYY")
        col3, col4 = st.columns(2)
        forma = col3.selectbox("Forma de pagamento", formas_opcoes, index=forma_idx)
        status = col4.selectbox(
            "Status", status_opcoes, index=status_opcoes.index(dados["status"]),
            format_func=lambda s: _STATUS_LABEL[s],
        )
        data_pagamento = dados["data_pagamento"]
        if status == "pago":
            data_pagamento = st.date_input(
                "Data do pagamento", value=dados["data_pagamento"] or date.today(), format="DD/MM/YYYY"
            )
        bt1, bt2 = st.columns(2)
        salvar = bt1.form_submit_button("Salvar", type="primary")
        cancelar = bt2.form_submit_button("Cancelar")

    if cancelar:
        _limpar_acao_pagamento()
        st.rerun()

    if salvar:
        if not referencia.strip():
            st.error("A referência não pode ficar em branco.")
            return
        try:
            with Session() as s:
                atualizar_pagamento(
                    s,
                    pagamento_id,
                    referencia=referencia.strip(),
                    valor=Decimal(str(valor)),
                    vencimento=vencimento,
                    forma_pagamento=forma or None,
                    status=status,
                    data_pagamento=data_pagamento if status == "pago" else None,
                )
            st.success("Pagamento atualizado.")
            _limpar_acao_pagamento()
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao atualizar: {e}")


def _confirmar_exclusao_pagamento(pagamento_id: int) -> None:
    with Session() as s:
        pg = buscar_pagamento(s, pagamento_id)
        if pg is None:
            st.error("Pagamento não encontrado.")
            _limpar_acao_pagamento()
            return
        aluno_nome = pg.matricula.aluno.nome if pg.matricula and pg.matricula.aluno else "?"
        referencia = pg.referencia or f"#{pg.id}"
        valor = float(pg.valor)

    aviso_perigo_sonoro(
        f"Você está prestes a excluir permanentemente o pagamento "
        f"<strong>{referencia}</strong> (R$ {valor:.2f}) de <strong>{aluno_nome}</strong>. "
        f"Esta ação NÃO PODE SER DESFEITA.",
        key=f"excl_pgto_{pagamento_id}",
    )

    usuario_id = (st.session_state.get("usuario") or {}).get("id")

    with st.form(f"form_confirmar_exclusao_pagamento_{pagamento_id}"):
        senha = st.text_input("Digite sua senha para confirmar a exclusão", type="password")
        col1, col2 = st.columns(2)
        confirmar = col1.form_submit_button("Confirmar exclusão", type="primary")
        cancelar = col2.form_submit_button("Cancelar")

    if cancelar:
        _limpar_acao_pagamento()
        st.rerun()

    if confirmar:
        if not usuario_id:
            st.error("Sessão inválida. Faça login novamente.")
        elif not senha:
            st.error("Digite sua senha para confirmar.")
        else:
            with Session() as s:
                senha_ok = verificar_senha_usuario(s, usuario_id, senha)
            if not senha_ok:
                st.error("Senha incorreta. A exclusão não foi realizada.")
            else:
                try:
                    with Session() as s:
                        excluir_pagamento(s, pagamento_id)
                    st.success("Pagamento excluído.")
                    _limpar_acao_pagamento()
                    st.rerun()
                except Exception:
                    st.error("Não foi possível excluir este pagamento.")


# ─── ABA: NOVO PAGAMENTO ─────────────────────────────────────────────────────

def _tab_novo() -> None:
    # Busca e seleção do aluno — digitar mostra sugestões, clicar seleciona
    aluno_id = busca_com_selecao(
        _busca_alunos_ativos,
        key="busca_aluno_pgto",
        placeholder="Digite o nome ou CPF do aluno...",
        label="Buscar aluno por nome ou CPF *",
    )

    if not aluno_id:
        st.info("Busque e selecione um aluno para continuar.")
        return

    with Session() as s:
        aluno = buscar_aluno(s, aluno_id)
        if aluno is None or aluno.status != "ativo":
            st.warning("Este aluno não está mais ativo. Busque outro aluno.")
            return
        aluno_nome = aluno.nome

    # Matrículas ativas do aluno selecionado
    with Session() as s:
        matriculas = listar_matriculas(s, aluno_id=aluno_id, status="ativa")
        snapshot_mat = []
        for m in matriculas:
            if m.turma and m.turma.curso:
                desc = f"{m.turma.curso.idioma} — {m.turma.curso.nivel}"
                if m.turma.dias_horario:
                    desc += f"  ·  {m.turma.dias_horario}"
            else:
                desc = f"Matrícula #{m.id}"
            snapshot_mat.append({
                "id": m.id,
                "label": desc,
                "valor_acordado": float(m.valor_acordado) if m.valor_acordado else 0.0,
            })

    if not snapshot_mat:
        st.info("Este aluno não possui matrículas ativas.")
        return

    mat_labels = [m["label"] for m in snapshot_mat]
    mat_idx = st.selectbox("Matrícula *", range(len(mat_labels)), format_func=lambda i: mat_labels[i], key="sel_mat_pgto")
    mat_sel = snapshot_mat[mat_idx]

    st.divider()

    col1, col2 = st.columns(2)
    referencia = col1.text_input(
        "Referência (mês/competência) *",
        placeholder="ex.: Jul/2026",
        key="ref_pgto",
    )
    valor = col2.number_input(
        "Valor (R$) *",
        value=mat_sel["valor_acordado"],
        min_value=0.0,
        step=10.0,
        format="%.2f",
        key="val_pgto",
    )

    col3, col4 = st.columns(2)
    vencimento = col3.date_input(
        "Vencimento *",
        value=date.today(),
        format="DD/MM/YYYY",
        key="venc_pgto",
    )
    forma = col4.selectbox(
        "Forma de pagamento (opcional)",
        [""] + _FORMAS_PAGAMENTO,
        key="forma_novo_pgto",
    )

    ja_pago = st.checkbox("Marcar este pagamento como já realizado", key="ja_pago_novo_pgto")
    data_pgto_novo = None
    if ja_pago:
        dcol1, dcol2 = st.columns(2)
        data_pgto_novo = dcol1.date_input(
            "Data do pagamento *",
            value=date.today(),
            format="DD/MM/YYYY",
            key="data_pgto_novo_pgto",
        )
        if not forma:
            dcol2.warning("Selecione a forma de pagamento acima.")

    st.divider()
    if st.button("Gerar pagamento", type="primary", key="btn_gerar_pgto"):
        if not referencia.strip():
            st.error("Informe a referência (mês/competência).")
            return
        if ja_pago and not forma:
            st.error("Informe a forma de pagamento para marcar como já pago.")
            return
        try:
            with Session() as s:
                pagamento = gerar_pagamento(
                    s,
                    matricula_id=mat_sel["id"],
                    referencia=referencia.strip(),
                    valor=Decimal(str(valor)),
                    vencimento=vencimento,
                    forma_pagamento=forma or None,
                )
                if ja_pago:
                    registrar_baixa(s, pagamento.id, data_pgto_novo, forma)
            if ja_pago:
                st.success(f"Pagamento de **{referencia}** gerado e marcado como **pago** para **{aluno_nome}**.")
            else:
                st.success(f"Pagamento de **{referencia}** gerado para **{aluno_nome}**.")
        except ValueError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"Erro ao gerar pagamento: {e}")
