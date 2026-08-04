"""
ui/cabecalho.py

Cabeçalho fixo no canto superior direito: avatar do usuário (clique abre um
popover para trocar/remover a foto) e um botão para alternar entre tema
claro e escuro. Substitui os botões padrão do Streamlit (Deploy / menu ⋮),
que ficam ocultos via .streamlit/config.toml (toolbarMode = "minimal").
"""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from core.cadastros import atualizar_avatar_usuario, atualizar_tema_usuario, remover_avatar_usuario
from database.conexao import Session
from ui.icones import icone_md

_EXTENSOES_PERMITIDAS = ["png", "jpg", "jpeg"]


def _avatar_data_uri(caminho: str | None) -> str | None:
    if not caminho:
        return None
    arquivo = Path(caminho)
    if not arquivo.exists():
        return None
    extensao = arquivo.suffix.lstrip(".").lower()
    mime = "image/jpeg" if extensao in ("jpg", "jpeg") else f"image/{extensao}"
    b64 = base64.b64encode(arquivo.read_bytes()).decode()
    return f"data:{mime};base64,{b64}"


def mostrar_cabecalho(usuario: dict) -> None:
    data_uri = _avatar_data_uri(usuario.get("foto"))
    tema_atual = usuario.get("tema", "claro")
    proximo_tema = "claro" if tema_atual == "escuro" else "escuro"
    icone_tema = icone_md("sun") if tema_atual == "escuro" else icone_md("moon")

    estilo_avatar = (
        f"background-image: url('{data_uri}'); background-size: cover; "
        f"background-position: center; color: transparent;"
        if data_uri else ""
    )

    st.markdown(
        f"""
        <style>
        .st-key-cabecalho_topo {{
            position: fixed;
            top: 0.7rem;
            right: 1.4rem;
            left: auto !important;
            z-index: 1000000;
            width: fit-content !important;
            min-width: 0 !important;
        }}
        .st-key-cabecalho_topo [data-testid="stHorizontalBlock"] {{
            align-items: center;
            gap: 0.4rem;
            width: fit-content !important;
            min-width: 0 !important;
        }}
        .st-key-cabecalho_topo [data-testid="stColumn"] {{
            width: fit-content !important;
            min-width: 0 !important;
            flex: 0 0 auto !important;
        }}
        .st-key-btn_tema button {{
            border-radius: 50% !important;
            width: 2.4rem;
            height: 2.4rem;
            padding: 0 !important;
        }}
        .st-key-avatar_popover button {{
            border-radius: 50% !important;
            width: 2.4rem;
            height: 2.4rem;
            padding: 0 !important;
            font-size: 1.1rem;
            {estilo_avatar}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="cabecalho_topo"):
        col_tema, col_avatar = st.columns(2)

        with col_tema:
            if st.button(icone_tema, key="btn_tema", help="Alternar tema claro/escuro"):
                with Session() as s:
                    atualizar_tema_usuario(s, usuario["id"], proximo_tema)
                st.session_state["usuario"]["tema"] = proximo_tema
                st.rerun()

        with col_avatar:
            rotulo_avatar = " " if data_uri else icone_md("user")
            with st.popover(rotulo_avatar, key="avatar_popover"):
                st.markdown(f"**{usuario['nome']}**")
                if data_uri:
                    st.image(usuario["foto"], width=120)

                with st.form("form_avatar", clear_on_submit=True):
                    arquivo = st.file_uploader(
                        "Nova foto", type=_EXTENSOES_PERMITIDAS, key="upload_avatar"
                    )
                    enviar = st.form_submit_button("Salvar foto")
                if enviar and arquivo is not None:
                    extensao = arquivo.name.rsplit(".", 1)[-1].lower()
                    with Session() as s:
                        caminho = atualizar_avatar_usuario(s, usuario["id"], arquivo.getvalue(), extensao)
                    st.session_state["usuario"]["foto"] = caminho
                    st.rerun()

                if data_uri and st.button("Remover foto", key="btn_remover_avatar"):
                    with Session() as s:
                        remover_avatar_usuario(s, usuario["id"])
                    st.session_state["usuario"]["foto"] = None
                    st.rerun()
