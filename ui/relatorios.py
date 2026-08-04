"""
ui/relatorios.py

Tela de relatórios.

Permissões:
  - Coordenadora: acesso total (frequência + financeiro).
  - Secretário: acesso total (frequência + financeiro, view-only).
  - Professor: somente frequência das próprias turmas; sem dados financeiros.
"""

from __future__ import annotations

import io
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from core.auth import pode
from core.relatorios import (
    listar_turmas_com_contexto,
    relatorio_frequencia_turma,
    relatorio_pagamentos,
    resumo_financeiro,
)
from database.conexao import Session
from ui.componentes import seletor_abas
from ui.icones import icone_md

_STATUS_ICONE = {"pago": "✅", "pendente": "🟡", "atrasado": "🔴"}
_STATUS_LABEL = {"pago": "Pago", "pendente": "Pendente", "atrasado": "Atrasado"}
_FILTRO_STATUS = {"Todos": None, "Pagos": "pago", "Pendentes": "pendente", "Atrasados": "atrasado"}


def mostrar() -> None:
    st.title("Relatórios")
    usuario = st.session_state.get("usuario", {})
    papel = usuario.get("papel", "")

    ver_financeiro = pode(papel, "relatorios") or pode(papel, "relatorios_parcial")

    if ver_financeiro:
        aba = seletor_abas(
            {
                "frequencia": f"{icone_md('clipboard_check')}  Frequência",
                "financeiro": f"{icone_md('wallet')}  Financeiro",
            },
            key="aba_relatorios",
        )
        if aba == "frequencia":
            _tab_frequencia(papel, usuario.get("id"))
        else:
            _tab_financeiro()
    else:
        _tab_frequencia(papel, usuario.get("id"))


# ─── RELATÓRIO DE FREQUÊNCIA ─────────────────────────────────────────────────

def _tab_frequencia(papel: str, usuario_id: int | None) -> None:
    professor_id = usuario_id if papel == "professor" else None

    with Session() as s:
        turmas = listar_turmas_com_contexto(s, professor_id=professor_id)

    if not turmas:
        if papel == "professor":
            st.info("Você não está vinculado a nenhuma turma.")
        else:
            st.info("Nenhuma turma cadastrada.")
        return

    turma_labels = [t["label"] for t in turmas]
    turma_idx = st.selectbox("Turma", range(len(turma_labels)), format_func=lambda i: turma_labels[i])
    turma_sel = turmas[turma_idx]

    if st.button("Gerar relatório", key="btn_gerar_freq"):
        with Session() as s:
            dados = relatorio_frequencia_turma(s, turma_sel["id"])

        if not dados:
            st.warning("Esta turma não possui alunos com matrícula ativa ou nenhuma frequência registrada.")
            return

        df = pd.DataFrame(dados).rename(columns={
            "aluno": "Aluno",
            "total_aulas": "Total de aulas",
            "presentes": "Presentes",
            "ausentes": "Ausentes",
            "justificados": "Justificados",
            "percentual_presenca": "% Presença",
        })

        # Formata a coluna de percentual
        df["% Presença"] = df["% Presença"].apply(
            lambda v: f"{v:.1f}%" if v is not None else "—"
        )

        st.subheader(f"Frequência — {turma_sel['label']}")
        st.dataframe(df, hide_index=True, use_container_width=True)

        # Métricas resumo
        total_alunos = len(dados)
        if total_alunos:
            media_presenca = sum(
                d["percentual_presenca"] for d in dados if d["percentual_presenca"] is not None
            )
            n_com_registro = sum(1 for d in dados if d["percentual_presenca"] is not None)
            media_str = f"{media_presenca / n_com_registro:.1f}%" if n_com_registro else "—"
        else:
            media_str = "—"

        m1, m2 = st.columns(2)
        m1.metric("Alunos", total_alunos)
        m2.metric("Média de presença", media_str)

        # Download CSV
        csv = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Baixar CSV",
            data=csv,
            file_name=f"frequencia_{turma_sel['id']}_{date.today()}.csv",
            mime="text/csv",
        )


# ─── RELATÓRIO FINANCEIRO ────────────────────────────────────────────────────

def _tab_financeiro() -> None:
    st.subheader("Filtros")
    col1, col2, col3 = st.columns(3)
    filtro_status = col1.selectbox("Status", list(_FILTRO_STATUS.keys()))

    hoje = date.today()
    data_inicio = col2.date_input("Vencimento de", value=hoje.replace(day=1), format="DD/MM/YYYY")
    data_fim = col3.date_input("Vencimento até", value=hoje, format="DD/MM/YYYY")

    if st.button("Gerar relatório", key="btn_gerar_fin"):
        with Session() as s:
            dados = relatorio_pagamentos(
                s,
                status=_FILTRO_STATUS[filtro_status],
                data_inicio=data_inicio,
                data_fim=data_fim,
            )
            resumo = resumo_financeiro(s, data_inicio=data_inicio, data_fim=data_fim)

        # Métricas de resumo
        st.divider()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total recebido", f"R$ {resumo['pago']:,.2f}")
        m2.metric("Pendente", f"R$ {resumo['pendente']:,.2f}")
        m3.metric("Atrasado", f"R$ {resumo['atrasado']:,.2f}")
        total = resumo["pago"] + resumo["pendente"] + resumo["atrasado"]
        m4.metric("Total geral", f"R$ {total:,.2f}")

        if not dados:
            st.info("Nenhum pagamento encontrado para os filtros selecionados.")
            return

        df = pd.DataFrame(dados)
        df["vencimento"] = df["vencimento"].apply(
            lambda d: d.strftime("%d/%m/%Y") if d else "—"
        )
        df["data_pagamento"] = df["data_pagamento"].apply(
            lambda d: d.strftime("%d/%m/%Y") if d else "—"
        )
        df["status"] = df["status"].apply(lambda s: f"{_STATUS_ICONE.get(s, '')} {_STATUS_LABEL.get(s, s)}")
        df["valor"] = df["valor"].apply(lambda v: f"R$ {v:,.2f}")

        df = df.drop(columns=["id"]).rename(columns={
            "aluno": "Aluno",
            "turma": "Turma",
            "referencia": "Referência",
            "valor": "Valor",
            "vencimento": "Vencimento",
            "data_pagamento": "Data pagamento",
            "forma_pagamento": "Forma",
            "status": "Status",
        })

        st.caption(f"{len(df)} registro(s)")
        st.dataframe(df, hide_index=True, use_container_width=True)

        csv = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Baixar CSV",
            data=csv,
            file_name=f"pagamentos_{date.today()}.csv",
            mime="text/csv",
        )
