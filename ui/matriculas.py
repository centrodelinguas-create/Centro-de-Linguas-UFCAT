"""
ui/matriculas.py

Tela de matrículas: lista com filtros e formulário de nova matrícula.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import streamlit as st

from core.auth import verificar_senha_usuario
from core.cadastros import buscar_aluno, listar_alunos, listar_cursos, listar_professores, listar_turmas
from core.contratos import MAX_CURSOS_POR_CONTRATO, TIPOS_CONTRATO, gerar_contrato, nome_arquivo_contrato
from core.documentos import gerar_docx_matricula, gerar_pdf_matricula, nome_arquivo_matricula
from core.matriculas import (
    atualizar_matricula,
    atualizar_status_matricula,
    atualizar_valor_matricula,
    buscar_matricula,
    criar_matricula,
    excluir_matricula,
    listar_matriculas,
)
from core.texto import bate_busca_pessoa, normaliza_busca
from database.conexao import Session
from ui.componentes import aviso_perigo_sonoro, busca_com_selecao, seletor_abas
from ui.icones import icone_md, ponto_status

_STATUS_COR = {"ativa": "verde", "cancelada": "vermelho", "concluida": "azul"}
_STATUS_LABEL = {"ativa": "Ativa", "cancelada": "Cancelada", "concluida": "Concluída"}


def _status_icone(status: str) -> str:
    return ponto_status(_STATUS_COR.get(status, "cinza"))


def _botoes_download_matricula(matricula_id: int, aluno_nome: str, *, key: str) -> None:
    """Botões para baixar o comprovante da matrícula em Word e PDF.

    Os arquivos só são gerados sob demanda (ao clicar), para não pesar a
    lista inteira de matrículas a cada renderização.
    """
    cache_key = f"_doc_bytes_{key}"
    cache = st.session_state.get(cache_key)

    if cache is None:
        if st.button(f"{icone_md('download')}  Gerar comprovante (Word / PDF)", key=f"{key}_gerar"):
            with Session() as s:
                st.session_state[cache_key] = {
                    "docx": gerar_docx_matricula(s, matricula_id),
                    "pdf": gerar_pdf_matricula(s, matricula_id),
                }
            st.rerun()
        return

    col_word, col_pdf = st.columns(2)
    col_word.download_button(
        f"{icone_md('download')}  Baixar Word",
        data=cache["docx"],
        file_name=nome_arquivo_matricula(matricula_id, aluno_nome, "docx"),
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        key=f"{key}_docx",
    )
    col_pdf.download_button(
        f"{icone_md('download')}  Baixar PDF",
        data=cache["pdf"],
        file_name=nome_arquivo_matricula(matricula_id, aluno_nome, "pdf"),
        mime="application/pdf",
        key=f"{key}_pdf",
    )


def _busca_alunos_ativos_matricula(termo: str) -> list[tuple[str, int]]:
    """Sugestões para a Nova Matrícula: só alunos ativos, retornando (rótulo, id)."""
    return _busca_alunos(termo, apenas_ativos=True)


def _busca_alunos_lista(termo: str) -> list[tuple[str, int]]:
    """Sugestões para a Lista de Matrículas: qualquer aluno (ativo ou não)."""
    return _busca_alunos(termo, apenas_ativos=False)


def _busca_alunos(termo: str, *, apenas_ativos: bool) -> list[tuple[str, int]]:
    with Session() as s:
        resultados = [
            a for a in listar_alunos(s, status="ativo" if apenas_ativos else None)
            if bate_busca_pessoa(termo, a.nome, a.cpf_contratante)
        ]
    resultados.sort(key=lambda a: normaliza_busca(a.nome))
    return [
        (f"{a.nome}{' · CPF ' + a.cpf_contratante if a.cpf_contratante else ''}", a.id)
        for a in resultados[:25]
    ]


_FILTRO_STATUS = {
    "Todas": None,
    "Ativas": "ativa",
    "Canceladas": "cancelada",
    "Concluídas": "concluida",
}


def mostrar() -> None:
    st.title("Matrículas")
    aba = seletor_abas(
        {
            "lista": f"{icone_md('list')}  Lista de Matrículas",
            "nova": f"{icone_md('circle_plus')}  Nova Matrícula",
            "contrato": f"{icone_md('download')}  Gerar Contrato",
        },
        key="aba_matriculas",
    )
    if aba == "lista":
        _tab_lista()
    elif aba == "nova":
        _tab_nova()
    else:
        _tab_contrato()


# ─── ABA: LISTA ──────────────────────────────────────────────────────────────

def _tab_lista() -> None:
    acao = st.session_state.get("acao_matricula", "")
    matricula_id_acao = st.session_state.get("matricula_id_acao")

    if acao == "editar" and matricula_id_acao:
        _form_editar_matricula(matricula_id_acao)
        st.divider()

    if acao == "excluir" and matricula_id_acao:
        _confirmar_exclusao_matricula(matricula_id_acao)
        st.divider()

    # Filtros
    col1, col2, col3 = st.columns([3, 1, 1])
    filtro_status = col2.selectbox("Status", list(_FILTRO_STATUS.keys()))
    ordem = col3.selectbox("Ordenar por", ["Nome (A-Z)", "Nome (Z-A)"])
    with col1:
        aluno_filtro_id = busca_com_selecao(
            _busca_alunos_lista,
            key="busca_mat_lista_sel",
            placeholder="Digite o nome ou CPF do aluno...",
            label="Buscar aluno pelo nome",
        )

    with Session() as s:
        matriculas = listar_matriculas(s, status=_FILTRO_STATUS[filtro_status])
        snapshot = []
        for m in matriculas:
            if aluno_filtro_id and m.aluno_id != aluno_filtro_id:
                continue
            aluno_nome = m.aluno.nome if m.aluno else "?"
            turma_desc = "?"
            mensalidade_padrao = None
            if m.turma and m.turma.curso:
                turma_desc = f"{m.turma.curso.idioma} — {m.turma.curso.nivel}"
                mensalidade_padrao = float(m.turma.curso.mensalidade)
                if m.turma.dias_horario:
                    turma_desc += f"  ·  {m.turma.dias_horario}"
            snapshot.append({
                "id": m.id,
                "aluno_nome": aluno_nome,
                "turma_desc": turma_desc,
                "status": m.status,
                "valor_acordado": float(m.valor_acordado) if m.valor_acordado else 0.0,
                "mensalidade_padrao": mensalidade_padrao,
                "data": m.data,
            })

    snapshot.sort(key=lambda m: normaliza_busca(m["aluno_nome"]), reverse=(ordem == "Nome (Z-A)"))

    st.caption(f"{len(snapshot)} matrícula(s) encontrada(s)")

    if not snapshot:
        st.info("Nenhuma matrícula encontrada.")
        return

    for m in snapshot:
        icone = _status_icone(m["status"])
        label = _STATUS_LABEL.get(m["status"], m["status"])
        header = f"{icone} **{m['aluno_nome']}**  ·  {m['turma_desc']}  ·  {label}"
        with st.expander(header, expanded=bool(aluno_filtro_id)):
            col1, col2, col3 = st.columns(3)
            col1.write(f"**Data:** {m['data'].strftime('%d/%m/%Y') if m['data'] else '—'}")
            col2.write(f"**Valor mensal:** R$ {m['valor_acordado']:.2f}")
            col3.write(f"**ID:** {m['id']}")

            # Edição inline do valor (só para matrículas ativas)
            if m["status"] == "ativa":
                novo_valor = st.number_input(
                    "Alterar valor mensal (R$)",
                    value=m["valor_acordado"],
                    min_value=0.0,
                    step=10.0,
                    format="%.2f",
                    key=f"valor_{m['id']}",
                )
                bt1, bt2, bt3, _ = st.columns([1.2, 1, 1, 3])
                if bt1.button("Salvar valor", key=f"salvar_valor_{m['id']}"):
                    with Session() as s:
                        atualizar_valor_matricula(s, m["id"], Decimal(str(novo_valor)))
                    st.success("Valor atualizado.")
                    st.rerun()
                if bt2.button("Concluir", key=f"concluir_{m['id']}"):
                    with Session() as s:
                        atualizar_status_matricula(s, m["id"], "concluida")
                    st.success("Matrícula concluída.")
                    st.rerun()
                if bt3.button("Cancelar", key=f"cancelar_{m['id']}"):
                    with Session() as s:
                        atualizar_status_matricula(s, m["id"], "cancelada")
                    st.warning("Matrícula cancelada.")
                    st.rerun()

            st.divider()
            _botoes_download_matricula(m["id"], m["aluno_nome"], key=f"lista_{m['id']}")

            st.divider()
            bt_edit, bt_del, _ = st.columns([1, 1, 4])
            if bt_edit.button(f"{icone_md('pencil')}  Editar", key=f"editar_mat_{m['id']}"):
                st.session_state.update(acao_matricula="editar", matricula_id_acao=m["id"])
                st.rerun()
            if bt_del.button(f"{icone_md('trash_2')}  Excluir", key=f"excluir_mat_{m['id']}"):
                st.session_state.update(acao_matricula="excluir", matricula_id_acao=m["id"])
                st.rerun()


def _limpar_acao_matricula() -> None:
    st.session_state.pop("acao_matricula", None)
    st.session_state.pop("matricula_id_acao", None)


def _form_editar_matricula(matricula_id: int) -> None:
    with Session() as s:
        m = buscar_matricula(s, matricula_id)
        if m is None:
            st.error("Matrícula não encontrada.")
            _limpar_acao_matricula()
            return
        aluno_nome = m.aluno.nome if m.aluno else "?"
        turma_atual_id = m.turma_id
        valor_atual = float(m.valor_acordado) if m.valor_acordado else 0.0
        data_atual = m.data
        status_atual = m.status
        snapshot_turmas = []
        for t in listar_turmas(s):
            if not t.curso or not t.professor:
                continue
            snapshot_turmas.append({
                "id": t.id,
                "label": f"{t.curso.idioma} — {t.curso.nivel}  ·  Prof. {t.professor.nome}  ·  {t.dias_horario or 'horário a definir'}",
            })

    if not snapshot_turmas:
        st.warning("Não há turmas cadastradas para associar a esta matrícula.")
        if st.button("Fechar", key=f"fechar_edicao_mat_{matricula_id}"):
            _limpar_acao_matricula()
            st.rerun()
        return

    st.subheader(f"{icone_md('pencil')}  Editar matrícula — {aluno_nome}")

    turma_ids = [t["id"] for t in snapshot_turmas]
    turma_labels = [t["label"] for t in snapshot_turmas]
    idx_atual = turma_ids.index(turma_atual_id) if turma_atual_id in turma_ids else 0
    status_opcoes = list(_STATUS_LABEL.keys())

    with st.form(f"form_editar_matricula_{matricula_id}"):
        turma_idx = st.selectbox(
            "Turma", range(len(turma_labels)), index=idx_atual, format_func=lambda i: turma_labels[i]
        )
        col1, col2 = st.columns(2)
        novo_valor = col1.number_input(
            "Valor mensal (R$)", value=valor_atual, min_value=0.0, step=10.0, format="%.2f"
        )
        nova_data = col2.date_input("Data da matrícula", value=data_atual, format="DD/MM/YYYY")
        novo_status = st.selectbox(
            "Status",
            status_opcoes,
            index=status_opcoes.index(status_atual),
            format_func=lambda s: _STATUS_LABEL[s],
        )
        bt1, bt2 = st.columns(2)
        salvar = bt1.form_submit_button("Salvar", type="primary")
        cancelar = bt2.form_submit_button("Cancelar")

    if cancelar:
        _limpar_acao_matricula()
        st.rerun()

    if salvar:
        try:
            with Session() as s:
                atualizar_matricula(
                    s,
                    matricula_id,
                    turma_id=turma_ids[turma_idx],
                    valor_acordado=Decimal(str(novo_valor)),
                    data=nova_data,
                    status=novo_status,
                )
            st.success("Matrícula atualizada.")
            _limpar_acao_matricula()
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao atualizar: {e}")


def _confirmar_exclusao_matricula(matricula_id: int) -> None:
    with Session() as s:
        m = buscar_matricula(s, matricula_id)
        if m is None:
            st.error("Matrícula não encontrada.")
            _limpar_acao_matricula()
            return
        aluno_nome = m.aluno.nome if m.aluno else "?"
        turma_desc = "?"
        if m.turma and m.turma.curso:
            turma_desc = f"{m.turma.curso.idioma} — {m.turma.curso.nivel}"

    aviso_perigo_sonoro(
        f"Você está prestes a excluir permanentemente a matrícula de "
        f"<strong>{aluno_nome}</strong> em <strong>{turma_desc}</strong>. "
        f"Pagamentos e frequências vinculados a ela também podem ser perdidos. "
        f"Esta ação NÃO PODE SER DESFEITA.",
        key=f"excl_mat_{matricula_id}",
    )

    usuario_id = (st.session_state.get("usuario") or {}).get("id")

    with st.form(f"form_confirmar_exclusao_matricula_{matricula_id}"):
        senha = st.text_input("Digite sua senha para confirmar a exclusão", type="password")
        col1, col2 = st.columns(2)
        confirmar = col1.form_submit_button("Confirmar exclusão", type="primary")
        cancelar = col2.form_submit_button("Cancelar")

    if cancelar:
        _limpar_acao_matricula()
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
                        excluir_matricula(s, matricula_id)
                    st.success("Matrícula excluída.")
                    _limpar_acao_matricula()
                    st.rerun()
                except Exception:
                    st.error(
                        "Não foi possível excluir: esta matrícula possui pagamentos "
                        "ou registros de frequência vinculados."
                    )


# ─── ABA: NOVA MATRÍCULA ─────────────────────────────────────────────────────

def _tab_nova() -> None:
    # Carrega dados de referência
    with Session() as s:
        ha_alunos_ativos = bool(listar_alunos(s, status="ativo"))
        snapshot_turmas = []
        for t in listar_turmas(s):
            if not t.curso or not t.professor:
                continue
            snapshot_turmas.append({
                "id": t.id,
                "label": f"{t.curso.idioma} — {t.curso.nivel}  ·  Prof. {t.professor.nome}  ·  {t.dias_horario or 'horário a definir'}",
                "mensalidade": float(t.curso.mensalidade),
                "vagas": t.vagas,
            })

    if not ha_alunos_ativos:
        st.info("Não há alunos ativos cadastrados. Cadastre um aluno na página **Alunos** primeiro.")
        return
    if not snapshot_turmas:
        st.info("Não há turmas cadastradas. Cadastre uma turma na página **Cursos e Turmas** primeiro.")
        return

    # Busca e seleção do aluno — digitar mostra sugestões, clicar seleciona
    aluno_id = busca_com_selecao(
        _busca_alunos_ativos_matricula,
        key="busca_aluno_matricula",
        placeholder="Digite o nome ou CPF do aluno...",
        label="Aluno *",
    )
    if not aluno_id:
        st.session_state.pop("_matricula_recem_criada", None)
        st.info("Busque e selecione um aluno para continuar.")
        return

    criada = st.session_state.get("_matricula_recem_criada")
    if criada and criada["aluno_id"] != aluno_id:
        st.session_state.pop("_matricula_recem_criada", None)
        criada = None

    with Session() as s:
        aluno = buscar_aluno(s, aluno_id)
        if aluno is None or aluno.status != "ativo":
            st.warning("Este aluno não está mais ativo. Busque outro aluno.")
            return
        aluno_nome = aluno.nome

    # Seleção de turma
    turma_labels = [t["label"] for t in snapshot_turmas]
    turma_idx = st.selectbox("Turma *", range(len(turma_labels)), format_func=lambda i: turma_labels[i])
    turma_sel = snapshot_turmas[turma_idx]

    # Valor acordado (padrão = mensalidade do curso)
    col1, col2 = st.columns(2)
    valor = col1.number_input(
        "Valor mensal acordado (R$)",
        value=turma_sel["mensalidade"],
        min_value=0.0,
        step=10.0,
        format="%.2f",
        help="Deixe igual à mensalidade padrão ou ajuste para bolsas/descontos.",
    )
    data_mat = col2.date_input(
        "Data da matrícula",
        value=date.today(),
        format="DD/MM/YYYY",
    )

    # Aviso de vagas
    if turma_sel["vagas"]:
        st.caption(f"Vagas definidas na turma: {turma_sel['vagas']}")

    st.divider()
    if st.button("Matricular aluno", type="primary"):
        try:
            with Session() as s:
                matricula = criar_matricula(
                    s,
                    aluno_id=aluno_id,
                    turma_id=turma_sel["id"],
                    valor_acordado=Decimal(str(valor)),
                    data=data_mat,
                )
                st.session_state["_matricula_recem_criada"] = {
                    "id": matricula.id,
                    "aluno_id": aluno_id,
                    "aluno_nome": aluno_nome,
                }
            criada = st.session_state["_matricula_recem_criada"]
        except ValueError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"Erro ao matricular: {e}")

    if criada:
        st.success(f"Aluno **{criada['aluno_nome']}** matriculado com sucesso!")
        _botoes_download_matricula(
            criada["id"], criada["aluno_nome"], key=f"nova_mat_{criada['id']}"
        )


# ─── ABA: GERAR CONTRATO ─────────────────────────────────────────────────────

_TIPOS_COM_VARIACAO = {"interno", "interno_letras", "externo"}


def _tab_contrato() -> None:
    st.caption(
        "Preenche automaticamente um dos modelos oficiais da pasta "
        "**1 - MODELO DE CONTRATO** (dados do contratante, dos beneficiários, "
        "horário e o dia da assinatura). Aceita até "
        f"{MAX_CURSOS_POR_CONTRATO} cursos no mesmo contrato — do mesmo aluno "
        "(várias matrículas) ou de pessoas diferentes (contrato familiar, uma "
        "por curso). Disponível apenas em Word (.docx)."
    )

    selecionadas: list[dict] = st.session_state.setdefault("_contrato_selecionadas", [])

    if selecionadas:
        st.write(f"**Pessoas/cursos neste contrato** ({len(selecionadas)}/{MAX_CURSOS_POR_CONTRATO}):")
        for i, item in enumerate(selecionadas):
            col1, col2 = st.columns([6, 1])
            col1.markdown(f"**{item['aluno_nome']}** — {item['desc']}")
            if col2.button(f"{icone_md('trash_2')}  Remover", key=f"rm_contrato_{i}"):
                selecionadas.pop(i)
                st.session_state.pop("_contrato_gerado", None)
                st.rerun()
        st.divider()

    if len(selecionadas) < MAX_CURSOS_POR_CONTRATO:
        ja_incluidas_ids = {item["matricula_id"] for item in selecionadas}
        busca_key = f"busca_add_contrato_{len(selecionadas)}"
        st.write("**Adicionar aluno ao contrato:**")
        aluno_id = busca_com_selecao(
            _busca_alunos_lista,
            key=busca_key,
            placeholder="Digite o nome ou CPF do aluno...",
            label="Aluno",
        )
        if aluno_id:
            with Session() as s:
                aluno = buscar_aluno(s, aluno_id)
                if aluno is None:
                    st.error("Aluno não encontrado.")
                    return
                aluno_nome = aluno.nome
                snapshot = []
                for m in listar_matriculas(s, aluno_id=aluno_id):
                    if m.id in ja_incluidas_ids:
                        continue
                    desc = "?"
                    if m.turma and m.turma.curso:
                        desc = f"{m.turma.curso.idioma} — {m.turma.curso.nivel}"
                        if m.turma.dias_horario:
                            desc += f"  ·  {m.turma.dias_horario}"
                    snapshot.append({"id": m.id, "desc": desc, "status": m.status, "data": m.data})

            if not snapshot:
                st.info(f"**{aluno_nome}** não possui outras matrículas disponíveis para incluir.")
            else:
                vagas = MAX_CURSOS_POR_CONTRATO - len(selecionadas)
                st.write(f"Selecione até {vagas} curso(s) de **{aluno_nome}**:")
                escolhidos = []
                for m in snapshot:
                    rotulo = f"{m['desc']}  ·  {_STATUS_LABEL.get(m['status'], m['status'])}"
                    if st.checkbox(rotulo, key=f"chk_add_contrato_{aluno_id}_{m['id']}"):
                        escolhidos.append(m)

                if escolhidos and st.button("Adicionar ao contrato"):
                    if len(escolhidos) > vagas:
                        st.error(f"Este contrato só tem espaço para mais {vagas} curso(s).")
                    else:
                        for m in escolhidos:
                            selecionadas.append(
                                {
                                    "matricula_id": m["id"],
                                    "aluno_id": aluno_id,
                                    "aluno_nome": aluno_nome,
                                    "desc": m["desc"],
                                    "status": m["status"],
                                    "data": m["data"],
                                }
                            )
                        st.session_state.pop(f"_{busca_key}_id", None)
                        st.session_state.pop(f"_{busca_key}_nome", None)
                        st.session_state.pop(f"{busca_key}_sb", None)
                        st.session_state.pop("_contrato_gerado", None)
                        st.rerun()

    if not selecionadas:
        st.info("Busque e adicione ao menos um aluno/curso para continuar.")
        return

    st.divider()
    tipo_labels = dict(TIPOS_CONTRATO)
    tipo = st.selectbox(
        "Tipo de contrato", [chave for chave, _ in TIPOS_CONTRATO], format_func=lambda k: tipo_labels[k]
    )

    com_matricula = None
    pagamento = None
    if tipo in _TIPOS_COM_VARIACAO:
        col1, col2 = st.columns(2)
        com_matricula = (
            col1.radio("Matrícula", ["Com matrícula", "Sem matrícula"], horizontal=True)
            == "Com matrícula"
        )
        pagamento = (
            "a_vista"
            if col2.radio("Pagamento", ["À vista", "Parcelado"], horizontal=True) == "À vista"
            else "parcelado"
        )
    elif len(selecionadas) != 1:
        st.warning("Este tipo de contrato aceita apenas 1 curso — selecione só uma matrícula.")
        return

    data_padrao = max(m["data"] for m in selecionadas if m["data"]) if any(m["data"] for m in selecionadas) else date.today()
    data_assinatura = st.date_input(
        "Data do contrato (assinatura)", value=data_padrao, format="DD/MM/YYYY"
    )

    st.divider()
    if st.button("Gerar contrato", type="primary"):
        try:
            with Session() as s:
                docx_bytes = gerar_contrato(
                    s,
                    [m["matricula_id"] for m in selecionadas],
                    tipo,
                    com_matricula=com_matricula,
                    pagamento=pagamento,
                    dia_assinatura=data_assinatura,
                )
            nomes_unicos = list(dict.fromkeys(m["aluno_nome"] for m in selecionadas))
            nome_arquivo = nomes_unicos[0] if len(nomes_unicos) == 1 else f"{nomes_unicos[0]}_e_outros"
            st.session_state["_contrato_gerado"] = {"bytes": docx_bytes, "aluno_nome": nome_arquivo}
        except (ValueError, FileNotFoundError) as e:
            st.error(str(e))

    gerado = st.session_state.get("_contrato_gerado")
    if gerado:
        st.success("Contrato gerado. Confira os dados antes de imprimir/assinar.")
        st.download_button(
            f"{icone_md('download')}  Baixar contrato (Word)",
            data=gerado["bytes"],
            file_name=nome_arquivo_contrato(gerado["aluno_nome"]),
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        if st.button("Começar novo contrato"):
            st.session_state["_contrato_selecionadas"] = []
            st.session_state.pop("_contrato_gerado", None)
            st.rerun()
