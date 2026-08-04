"""
ui/login.py

Tela de login — exibida antes de qualquer outra tela enquanto não há sessão ativa.
"""

from __future__ import annotations

import streamlit as st

from core.auth import verificar_login
from database.conexao import Session


def mostrar_login() -> None:
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, col, _ = st.columns([1, 1.5, 1])
    with col:
        st.markdown("## Centro de Línguas")
        st.markdown("#### Acesso ao sistema")
        st.divider()
        with st.form("form_login"):
            login_val = st.text_input("Login")
            senha_val = st.text_input("Senha", type="password")
            entrar = st.form_submit_button("Entrar", type="primary", use_container_width=True)
        if entrar:
            if not login_val.strip() or not senha_val:
                st.error("Preencha o login e a senha.")
            else:
                with Session() as s:
                    usuario = verificar_login(s, login_val.strip(), senha_val)
                if usuario:
                    st.session_state["usuario"] = {
                        "id": usuario.id,
                        "nome": usuario.nome,
                        "papel": usuario.papel,
                        "login": usuario.login,
                        "tema": usuario.tema_preferido or "claro",
                        "foto": usuario.foto,
                    }
                    st.rerun()
                else:
                    st.error("Login ou senha incorretos.")
