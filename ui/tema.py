"""
ui/tema.py

Tema visual centralizado do sistema, inspirado no Google Material
(paleta Google: azul #1a73e8, superfícies claras, cantos arredondados).
Define variáveis CSS (claro/escuro, escolhido manualmente pelo usuário
— ver ui/cabecalho.py) e reestiliza os componentes padrão do Streamlit
(sidebar, botões, campos, cards, abas).

Chamar injetar_tema(tema) uma única vez, no início de main.py, passando
o tema preferido do usuário logado ("claro" ou "escuro").
"""

from __future__ import annotations

import streamlit as st

_VARS_COMUNS = {
    "--radius": "0.75rem",
    "--font-mono": "'Roboto Mono', 'SFMono-Regular', monospace",
    "--font-sans": "'Google Sans', 'Roboto', 'Inter', system-ui, sans-serif",
    "--letter-spacing": "0.01em",
}

_VARS_CLARO = {
    "--card": "#ffffff",
    "--ring": "#1a73e8",
    "--input": "#ffffff",
    "--muted": "#f1f3f4",
    "--accent": "#e8f0fe",
    "--border": "#dadce0",
    "--chart-1": "#4285f4",
    "--chart-2": "#34a853",
    "--chart-3": "#fbbc05",
    "--chart-4": "#ea4335",
    "--chart-5": "#a142f4",
    "--popover": "#ffffff",
    "--primary": "#1a73e8",
    "--sidebar": "#f8f9fa",
    "--secondary": "#f8f9fa",
    "--background": "#ffffff",
    "--foreground": "#1f1f1f",
    "--destructive": "#d93025",
    "--shadow-card": "0px 2px 8px rgba(60, 64, 67, 0.15)",
    "--sidebar-ring": "#1a73e8",
    "--sidebar-accent": "#e8f0fe",
    "--sidebar-border": "#dadce0",
    "--card-foreground": "#1f1f1f",
    "--sidebar-primary": "#1a73e8",
    "--muted-foreground": "#5f6368",
    "--accent-foreground": "#1967d2",
    "--popover-foreground": "#1f1f1f",
    "--primary-foreground": "#ffffff",
    "--sidebar-foreground": "#3c4043",
    "--secondary-foreground": "#3c4043",
    "--destructive-foreground": "#ffffff",
    "--sidebar-accent-foreground": "#1967d2",
    "--sidebar-primary-foreground": "#ffffff",
}

_VARS_ESCURO = {
    "--card": "#1e1f20",
    "--ring": "#a8c7fa",
    "--input": "#1e1f20",
    "--muted": "#2d2f31",
    "--accent": "#394457",
    "--border": "#444746",
    "--chart-1": "#8ab4f8",
    "--chart-2": "#81c995",
    "--chart-3": "#fde293",
    "--chart-4": "#f28b82",
    "--chart-5": "#d7aefb",
    "--popover": "#1e1f20",
    "--primary": "#a8c7fa",
    "--sidebar": "#1e1f20",
    "--secondary": "#282a2d",
    "--background": "#131314",
    "--foreground": "#e3e3e3",
    "--destructive": "#f28b82",
    "--shadow-card": "0px 4px 12px rgba(0, 0, 0, 0.3)",
    "--sidebar-ring": "#a8c7fa",
    "--sidebar-accent": "#394457",
    "--sidebar-border": "#444746",
    "--card-foreground": "#e3e3e3",
    "--sidebar-primary": "#a8c7fa",
    "--muted-foreground": "#9aa0a6",
    "--accent-foreground": "#d2e3fc",
    "--popover-foreground": "#e3e3e3",
    "--primary-foreground": "#062e6f",
    "--sidebar-foreground": "#e3e3e3",
    "--secondary-foreground": "#e3e3e3",
    "--destructive-foreground": "#601410",
    "--sidebar-accent-foreground": "#d2e3fc",
    "--sidebar-primary-foreground": "#062e6f",
}

_CSS_BASE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&family=Roboto+Mono:wght@400;500&display=swap');

/* ─── Base ────────────────────────────────────────────────────────────── */
html, body, [class*="css"] {
    font-family: var(--font-sans) !important;
    letter-spacing: var(--letter-spacing);
}
[data-testid="stAppViewContainer"],
[data-testid="stHeader"],
[data-testid="stMain"] {
    background: var(--background) !important;
    color: var(--foreground) !important;
}
[data-testid="stHeader"] { border-bottom: 1px solid var(--border); }

h1, h2, h3, h4, h5, h6, p, span, label, li {
    color: var(--foreground);
}

hr { border-color: var(--border) !important; margin: 0.6rem 0; }

/* ─── Sidebar ─────────────────────────────────────────────────────────── */
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] > div:first-child {
    background: var(--sidebar) !important;
    border-right: 1px solid var(--sidebar-border) !important;
}
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {
    color: var(--sidebar-foreground) !important;
    font-weight: 700;
}
section[data-testid="stSidebar"] .stCaption p {
    color: var(--muted-foreground) !important;
}
section[data-testid="stSidebar"] hr {
    border-color: var(--sidebar-border) !important;
}

/* Itens de navegação (st.radio transformado em lista de botões) */
section[data-testid="stSidebar"] [data-testid="stRadio"] label {
    display: flex !important;
    align-items: center !important;
    width: 100% !important;
    min-height: 44px !important;
    border-radius: var(--radius) !important;
    padding: 0 16px !important;
    cursor: pointer !important;
    transition: background 0.15s ease, color 0.15s ease !important;
    font-size: 13.5px !important;
    font-weight: 500 !important;
    overflow: hidden !important;
    user-select: none !important;
    margin-bottom: 4px !important;
    box-sizing: border-box !important;
    background: transparent;
    color: var(--sidebar-foreground);
    border: 1px solid transparent !important;
}
section[data-testid="stSidebar"] [data-testid="stRadio"] label p {
    margin: 0 !important;
    color: var(--sidebar-foreground) !important;
    font-size: inherit !important;
    font-weight: inherit !important;
}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p {
    color: var(--sidebar-primary-foreground) !important;
}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    background: var(--sidebar-accent) !important;
    color: var(--sidebar-accent-foreground) !important;
}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
    background: var(--sidebar-primary) !important;
    color: var(--sidebar-primary-foreground) !important;
    box-shadow: var(--shadow-card);
}

/* ─── Botões ──────────────────────────────────────────────────────────── */
.stButton button, [data-testid="stFormSubmitButton"] button {
    border-radius: var(--radius) !important;
    font-weight: 500 !important;
    transition: all 0.15s ease !important;
    border: 1px solid var(--border) !important;
}
.stButton button[kind="secondary"], [data-testid="stFormSubmitButton"] button[kind="secondary"] {
    background: var(--secondary) !important;
    color: var(--secondary-foreground) !important;
}
.stButton button[kind="secondary"]:hover, [data-testid="stFormSubmitButton"] button[kind="secondary"]:hover {
    background: var(--accent) !important;
    color: var(--accent-foreground) !important;
    border-color: var(--ring) !important;
}
.stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] {
    background: var(--primary) !important;
    color: var(--primary-foreground) !important;
    border-color: var(--primary) !important;
}
.stButton button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
    filter: brightness(0.92);
}
section[data-testid="stSidebar"] .stButton button {
    background: var(--secondary) !important;
    color: var(--sidebar-foreground) !important;
    border: 1px solid var(--sidebar-border) !important;
}
section[data-testid="stSidebar"] .stButton button:hover {
    background: var(--destructive) !important;
    color: var(--destructive-foreground) !important;
    border-color: var(--destructive) !important;
}

/* ─── Campos de formulário ────────────────────────────────────────────── */
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,
[data-testid="stTextArea"] textarea,
[data-baseweb="select"] > div {
    background: var(--input) !important;
    color: var(--foreground) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stNumberInput"] input:focus,
[data-testid="stDateInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {
    border-color: var(--ring) !important;
    box-shadow: 0 0 0 1px var(--ring) !important;
}

/* ─── Cards (expanders, forms) ────────────────────────────────────────── */
[data-testid="stExpander"] {
    background: var(--card) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    box-shadow: var(--shadow-card);
    overflow: hidden;
}
[data-testid="stExpander"] summary {
    color: var(--card-foreground) !important;
}
[data-testid="stForm"] {
    background: var(--card) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    padding: 1.25rem !important;
    box-shadow: var(--shadow-card);
}

/* ─── Seletor de seção em pílulas (st.pills, substitui st.tabs) ──────────── */
[data-testid="stButtonGroup"] {
    margin-bottom: 0.5rem;
}
[data-testid="stButtonGroup"] [data-baseweb="button-group"] {
    display: inline-flex !important;
    background: var(--card) !important;
    border-radius: 3rem !important;
    padding: 6px !important;
    gap: 4px !important;
    box-shadow: var(--shadow-card);
    box-sizing: border-box;
}
[data-testid="stButtonGroup"] [role="radio"] {
    color: var(--muted-foreground) !important;
    background: transparent !important;
    border: none !important;
    border-radius: 3rem !important;
    padding: 0.6rem 1.4rem !important;
    min-height: 2.75rem !important;
    font-size: 1rem !important;
    font-weight: 600 !important;
    cursor: pointer !important;
    transition: background 0.2s ease, color 0.2s ease !important;
}
[data-testid="stButtonGroup"] [role="radio"]:hover {
    background: var(--muted) !important;
    color: var(--foreground) !important;
}
[data-testid="stButtonGroup"] [role="radio"][aria-checked="true"] {
    background: var(--accent) !important;
    color: var(--accent-foreground) !important;
}
[data-testid="stButtonGroup"] [role="radio"][aria-checked="true"]:hover {
    background: var(--accent) !important;
}
[data-testid="stButtonGroup"] [role="radio"] p {
    color: inherit !important;
    font-weight: inherit !important;
    font-size: inherit !important;
}

/* ─── Alertas ─────────────────────────────────────────────────────────── */
[data-testid="stAlert"] {
    border-radius: var(--radius) !important;
}

/* ─── Tabelas / métricas ──────────────────────────────────────────────── */
[data-testid="stDataFrame"], [data-testid="stTable"] {
    border-radius: var(--radius) !important;
    overflow: hidden;
    border: 1px solid var(--border) !important;
}
[data-testid="stMetric"] {
    background: var(--card) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    padding: 1rem !important;
    box-shadow: var(--shadow-card);
}

/* ─── Indicador de carregamento ───────────────────────────────────────────
   O Streamlit já mostra um indicador nativo (stStatusWidget) toda vez que a
   tela está processando algo (troca de página, busca, salvar...). Aqui ele
   só fica maior/mais visível e ganha um aviso em português; o resto da tela
   esmaece levemente para deixar claro que é para aguardar. O atraso na
   transição evita "piscar" em ações instantâneas — só aparece se a espera
   durar mais que um instante. */
[data-testid="stStatusWidget"] {
    position: fixed !important;
    top: 76px !important;
    left: 50% !important;
    transform: translateX(-50%) !important;
    z-index: 999999 !important;
    background: var(--card) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    box-shadow: var(--shadow-card) !important;
    padding: 0.7rem 1.1rem !important;
}
[data-testid="stStatusWidget"] svg {
    width: 22px !important;
    height: 22px !important;
}
[data-testid="stStatusWidget"]::before {
    content: "Carregando, aguarde...";
    font-size: 13.5px;
    font-weight: 600;
    color: var(--foreground);
    margin-right: 0.5rem;
}
[data-testid="stAppViewContainer"] {
    transition: filter 0.15s ease, opacity 0.15s ease;
}
body:has([data-testid="stStatusWidget"]) [data-testid="stAppViewContainer"] {
    transition-delay: 0.2s;
    filter: blur(1.5px);
    opacity: 0.6;
    pointer-events: none;
}
</style>
"""


def _bloco_variaveis(tema: str) -> str:
    ativos = _VARS_ESCURO if tema == "escuro" else _VARS_CLARO
    linhas = "\n".join(f"    {chave}: {valor};" for chave, valor in {**_VARS_COMUNS, **ativos}.items())
    return f"<style>:root {{\n{linhas}\n}}</style>"


def injetar_tema(tema: str = "claro") -> None:
    st.markdown(_bloco_variaveis(tema), unsafe_allow_html=True)
    st.markdown(_CSS_BASE, unsafe_allow_html=True)
