"""
ui/componentes.py

Componentes de UI reutilizáveis entre as telas.
"""

from __future__ import annotations

import base64
import io
import math
import struct
import wave
from typing import Callable

import streamlit as st
from streamlit_searchbox import st_searchbox

from ui.icones import cor_status, icone_md

_MAX_SUGESTOES = 8
_MAX_HISTORICO = 5
_COR_DESTAQUE = {"claro": "#fff3b0", "escuro": "#5f5a2e"}


def tema_atual() -> str:
    """Lê o tema (claro/escuro) do usuário logado na sessão atual."""
    usuario = st.session_state.get("usuario") or {}
    return usuario.get("tema", "claro")


def busca_com_selecao(
    busca_func: Callable[[str], list[tuple[str, int]]],
    *,
    key: str,
    placeholder: str,
    label: str | None = None,
) -> int | None:
    """Campo de busca com autocomplete estilo Google: sugestões aparecem
    conforme o usuário digita (com debounce, sem travar a interface),
    navegáveis por teclado (setas/Enter/Esc), com o trecho buscado
    destacado. Campo vazio em foco mostra as últimas pessoas escolhidas
    nesta busca. `busca_func` recebe o termo digitado e devolve até
    `_MAX_SUGESTOES` tuplas (rótulo, id) — a busca em si (tolerante a
    acento/caixa) é responsabilidade de `busca_func`. Retorna o id
    escolhido, ou None enquanto nada foi selecionado.
    """
    id_key = f"_{key}_id"
    nome_key = f"_{key}_nome"
    historico_key = f"_{key}_historico"
    rotulos_key = f"_{key}_rotulos"
    vazio_key = f"_{key}_sem_resultado"

    selecionado_id = st.session_state.get(id_key)
    if selecionado_id:
        nome = st.session_state.get(nome_key, "")
        col1, col2 = st.columns([5, 1])
        col1.markdown(f"{icone_md('circle_check', cor=cor_status('verde'))}  **{nome}**")
        if col2.button("Trocar", key=f"{key}_trocar"):
            st.session_state.pop(id_key, None)
            st.session_state.pop(nome_key, None)
            # o componente guarda a última seleção internamente e a devolveria
            # de novo sem isso — precisa ser reinicializado do zero
            st.session_state.pop(f"{key}_sb", None)
            st.rerun()
        return selecionado_id

    historico: list[tuple[str, int]] = st.session_state.setdefault(historico_key, [])
    rotulos: dict[int, str] = st.session_state.setdefault(rotulos_key, {})

    def _opcoes_historico() -> list[tuple[str, int]]:
        opcoes = []
        for nome, id_ in historico:
            rotulos[id_] = nome
            opcoes.append((f"⏱︎  {nome}", id_))
        return opcoes

    def _buscar(termo: str) -> list[tuple[str, int]]:
        termo = termo.strip()
        if not termo:
            st.session_state[vazio_key] = False
            return _opcoes_historico()
        resultados = busca_func(termo)[:_MAX_SUGESTOES]
        for nome, id_ in resultados:
            rotulos[id_] = nome
        st.session_state[vazio_key] = not resultados
        return resultados

    tema = tema_atual()
    escolhido = st_searchbox(
        _buscar,
        key=f"{key}_sb",
        placeholder=placeholder,
        label=label,
        default_options=_opcoes_historico(),
        clear_on_submit=True,
        debounce=250,
        style_overrides={"searchbox": {"option": {"highlightColor": _COR_DESTAQUE[tema]}}},
    )

    if st.session_state.get(vazio_key):
        st.caption("Nenhum resultado encontrado.")

    if escolhido is None:
        return None

    nome_escolhido = rotulos.get(escolhido, "")
    st.session_state[id_key] = escolhido
    st.session_state[nome_key] = nome_escolhido

    historico[:] = [(n, i) for n, i in historico if i != escolhido]
    historico.insert(0, (nome_escolhido, escolhido))
    del historico[_MAX_HISTORICO:]

    st.rerun()


def _beep_alerta_data_uri() -> str:
    """Gera em memória um bipe curto de alerta (dois tons) como WAV
    base64, sem depender de nenhum arquivo de áudio externo."""
    taxa = 22050

    def _tom(freq: float, duracao: float) -> list[int]:
        n = int(taxa * duracao)
        return [int(32767 * 0.5 * math.sin(2 * math.pi * freq * i / taxa)) for i in range(n)]

    amostras = _tom(880, 0.15) + [0] * int(taxa * 0.06) + _tom(880, 0.15)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(b"".join(struct.pack("<h", s) for s in amostras))
    return "data:audio/wav;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def aviso_perigo_sonoro(mensagem: str, key: str) -> None:
    """Aviso visual (faixa vermelha pulsante) + sonoro (bipe de alerta),
    usado antes de ações destrutivas e irreversíveis (ex.: exclusões)."""
    st.markdown(
        f"""
        <style>
        @keyframes pulso_perigo_{key} {{
            0%   {{ box-shadow: 0 0 0 0 rgba(234, 67, 53, 0.55); }}
            70%  {{ box-shadow: 0 0 0 12px rgba(234, 67, 53, 0); }}
            100% {{ box-shadow: 0 0 0 0 rgba(234, 67, 53, 0); }}
        }}
        .aviso_perigo_{key} {{
            background: rgba(234, 67, 53, 0.12);
            border: 1px solid #ea4335;
            border-radius: 8px;
            padding: 0.9rem 1.1rem;
            margin-bottom: 0.6rem;
            animation: pulso_perigo_{key} 1.4s ease-out infinite;
        }}
        </style>
        <div class="aviso_perigo_{key}">⚠️ {mensagem}</div>
        <audio autoplay>
            <source src="{_beep_alerta_data_uri()}" type="audio/wav">
        </audio>
        """,
        unsafe_allow_html=True,
    )


def seletor_abas(opcoes: dict[str, str], key: str) -> str:
    """Seletor de seção em formato de pílulas (substitui st.tabs).

    `opcoes` é um dict {chave: rótulo_exibido}. Retorna a chave selecionada;
    a seleção é mantida em st.session_state[key] entre reruns.
    """
    chaves = list(opcoes.keys())
    return st.pills(
        key,
        chaves,
        format_func=lambda k: opcoes[k],
        default=chaves[0],
        key=key,
        label_visibility="collapsed",
        required=True,
    )
