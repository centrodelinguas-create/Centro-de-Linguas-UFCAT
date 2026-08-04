"""
ui/funcionarios.py

Tela de gestão de Funcionários (coordenadora, secretário, professor).
Acesso restrito à coordenadora.
"""

from __future__ import annotations

import streamlit as st

from core.auth import criar_usuario_sistema, redefinir_senha, PAPEIS_VALIDOS
from core.cadastros import buscar_usuario, excluir_usuario, listar_usuarios
from database.conexao import Session
from ui.icones import ponto_status

_PAPEL_LABEL = {"coordenadora": "Coordenadora", "secretario": "Secretário", "professor": "Professor"}


def mostrar() -> None:
    st.title("Funcionários")

    usuario_atual_id = st.session_state.get("usuario", {}).get("id")

    acao_func = st.session_state.get("acao_func", "")
    func_id_acao = st.session_state.get("func_id_acao")

    if acao_func == "excluir" and func_id_acao:
        _confirmar_del_usuario(func_id_acao)
        st.divider()

    with Session() as s:
        snapshot = [
            {
                "id": u.id,
                "nome": u.nome,
                "papel": u.papel,
                "login": u.login,
                "email": u.email or "—",
                "telefone": u.telefone or "—",
                "cpf": u.cpf or "—",
                "nascimento": u.nascimento,
                "ativo": u.ativo,
            }
            for u in listar_usuarios(s)
        ]

    st.caption(f"{len(snapshot)} funcionário(s) cadastrado(s)")

    for u in snapshot:
        eh_voce = u["id"] == usuario_atual_id
        status_icone = ponto_status("verde") if u["ativo"] else ponto_status("vermelho")
        papel_label = _PAPEL_LABEL.get(u["papel"], u["papel"])
        header = f"{status_icone} **{u['nome']}**  ·  {papel_label}  ·  login: `{u['login']}`"
        if eh_voce:
            header += "  ·  *(você)*"
        with st.expander(header):
            c1, c2, c3, c4 = st.columns(4)
            c1.write(f"**E-mail:** {u['email']}")
            c2.write(f"**Telefone:** {u['telefone']}")
            c3.write(f"**CPF:** {u['cpf']}")
            nasc_fmt = u["nascimento"].strftime("%d/%m/%Y") if u["nascimento"] else "—"
            c4.write(f"**Nascimento:** {nasc_fmt}")

            # Redefinir senha (inline, sem state extra)
            with st.form(f"form_reset_senha_{u['id']}"):
                col_s1, col_s2 = st.columns([2, 1])
                nova_senha = col_s1.text_input("Nova senha", type="password", key=f"ns_{u['id']}")
                col_s2.write("")
                col_s2.write("")
                resetar = col_s2.form_submit_button("Redefinir senha")
            if resetar:
                if not nova_senha.strip():
                    st.error("A nova senha não pode estar vazia.")
                elif len(nova_senha) < 4:
                    st.error("A senha deve ter pelo menos 4 caracteres.")
                else:
                    with Session() as s:
                        redefinir_senha(s, u["id"], nova_senha)
                    st.success(f"Senha de **{u['nome']}** redefinida.")

            if not eh_voce:
                _, b_del, __ = st.columns([3, 1, 3])
                if b_del.button("Excluir", key=f"del_f_{u['id']}"):
                    st.session_state.update(acao_func="excluir", func_id_acao=u["id"])
                    st.rerun()

    st.divider()
    st.subheader("Cadastrar funcionário")

    papeis_opcoes = list(PAPEIS_VALIDOS)
    papeis_labels = [_PAPEL_LABEL.get(p, p) for p in papeis_opcoes]

    with st.form("form_funcionario_novo", clear_on_submit=True):
        nome = st.text_input("Nome completo *")
        col1, col2, col3 = st.columns(3)
        login_val = col1.text_input("Login *", placeholder="login único")
        papel_idx = col2.selectbox("Papel *", range(len(papeis_labels)), format_func=lambda i: papeis_labels[i])
        cpf = col3.text_input("CPF", placeholder="000.000.000-00")
        col4, col5, col6 = st.columns(3)
        senha_val = col4.text_input("Senha *", type="password")
        email = col5.text_input("E-mail")
        nascimento_func = col6.date_input("Data de nascimento", value=None, format="DD/MM/YYYY")
        telefone = st.text_input("Telefone")
        cadastrar = st.form_submit_button("Cadastrar funcionário", type="primary")

    if cadastrar:
        if not nome.strip() or not login_val.strip() or not senha_val.strip():
            st.error("Nome, login e senha são obrigatórios.")
        elif len(senha_val) < 4:
            st.error("A senha deve ter pelo menos 4 caracteres.")
        else:
            try:
                papel_sel = papeis_opcoes[papel_idx]
                with Session() as s:
                    criar_usuario_sistema(
                        s,
                        nome=nome.strip(),
                        login=login_val.strip(),
                        senha=senha_val,
                        papel=papel_sel,
                        cpf=cpf.strip() or None,
                        nascimento=nascimento_func or None,
                        email=email.strip() or None,
                        telefone=telefone.strip() or None,
                    )
                st.success(f"**{nome.strip()}** cadastrado como {_PAPEL_LABEL.get(papel_sel, papel_sel)}.")
                st.rerun()
            except Exception as e:
                if "unique" in str(e).lower() or "duplicate" in str(e).lower():
                    st.error(f"O login '{login_val.strip()}' já está em uso.")
                else:
                    st.error(f"Erro ao cadastrar: {e}")


def _confirmar_del_usuario(usuario_id: int) -> None:
    with Session() as s:
        u = buscar_usuario(s, usuario_id)
        nome = u.nome if u else f"id={usuario_id}"
    st.warning(f"Excluir **{nome}**? Usuários com turmas vinculadas não podem ser excluídos.")
    b1, b2, _ = st.columns([1, 1, 5])
    if b1.button("Confirmar exclusão", type="primary", key="conf_del_func"):
        try:
            with Session() as s:
                excluir_usuario(s, usuario_id)
            st.success("Funcionário excluído.")
            _limpar()
            st.rerun()
        except Exception:
            st.error("Não foi possível excluir: este funcionário possui turmas ou registros vinculados.")
            _limpar()
    if b2.button("Cancelar", key="canc_del_func"):
        _limpar()
        st.rerun()


def _limpar() -> None:
    st.session_state.pop("acao_func", None)
    st.session_state.pop("func_id_acao", None)
