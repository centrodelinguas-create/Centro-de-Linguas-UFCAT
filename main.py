"""
main.py

Ponto de entrada da aplicação.
Execute com:  streamlit run main.py
"""

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Centro de Línguas",
    layout="wide",
    initial_sidebar_state="expanded",
)

from ui.login import mostrar_login  # noqa: E402
from ui import alunos, cabecalho, calendario, cursos_turmas, frequencia, funcionarios, matriculas, pagamentos, relatorios, tema  # noqa: E402
from ui.icones import icone_md  # noqa: E402

_TODAS_PAGINAS = {
    "Calendário":      calendario.mostrar,
    "Alunos":          alunos.mostrar,
    "Cursos e Turmas": cursos_turmas.mostrar,
    "Matrículas":      matriculas.mostrar,
    "Frequência":      frequencia.mostrar,
    "Pagamentos":      pagamentos.mostrar,
    "Relatórios":      relatorios.mostrar,
    "Funcionários":    funcionarios.mostrar,
}

_PAGINAS_POR_PAPEL: dict[str, list[str]] = {
    "coordenadora": ["Calendário", "Alunos", "Cursos e Turmas", "Matrículas", "Frequência", "Pagamentos", "Relatórios", "Funcionários"],
    "secretario":   ["Calendário", "Alunos", "Cursos e Turmas", "Matrículas", "Frequência", "Pagamentos", "Relatórios"],
    "professor":    ["Calendário", "Frequência", "Relatórios"],
}

_ICONES: dict[str, str] = {
    "Calendário":      icone_md("calendar"),
    "Alunos":          icone_md("users"),
    "Cursos e Turmas": icone_md("graduation_cap"),
    "Matrículas":      icone_md("clipboard_list"),
    "Frequência":      icone_md("clipboard_check"),
    "Pagamentos":      icone_md("wallet"),
    "Relatórios":      icone_md("bar_chart_3"),
    "Funcionários":    icone_md("id_card"),
}

_FUTURAS: list[str] = []

# ─── Gate de autenticação ────────────────────────────────────────────────────
if "usuario" not in st.session_state:
    mostrar_login()
    st.stop()

usuario = st.session_state["usuario"]
papel = usuario["papel"]
paginas_disponiveis = {
    k: v for k, v in _TODAS_PAGINAS.items()
    if k in _PAGINAS_POR_PAPEL.get(papel, [])
}
paginas_keys = list(paginas_disponiveis.keys())


# ─── JS: remoção dos círculos padrão do st.radio (vira lista de itens) ───────
def _injetar_nav_js() -> None:
    components.html(
        """
<script>
(function () {
  function run() {
    try {
      var doc = window.parent.document;
      var rg  = doc.querySelector(
        'section[data-testid="stSidebar"] [data-testid="stRadio"]'
      );
      if (!rg) return;

      /* Filtra apenas labels que contêm input[type=radio] —
         descarta o label vazio do cabeçalho do st.radio() */
      var lbls = Array.from(rg.querySelectorAll('label')).filter(function (lbl) {
        return !!lbl.querySelector('input[type="radio"]');
      });
      if (!lbls.length) return;

      lbls.forEach(function (lbl) {
        if (lbl._ns) return;

        /* Só marca como processado quando o container de texto (<p>)
           já existe — evita escondê-lo por engano numa corrida em que
           o rerender (ex.: troca de tema) ainda não terminou de montar
           o texto, o que travaria o label sem texto para sempre. */
        var temTexto = Array.from(lbl.children).some(function (ch) {
          return ch.tagName.toUpperCase() === 'P' || (ch.querySelector && ch.querySelector('p'));
        });
        if (!temTexto) return;
        lbl._ns = true;

        /* Esconde filhos que não são o container de texto */
        Array.from(lbl.children).forEach(function (ch) {
          if (ch.tagName.toUpperCase() === 'P') return;
          if (ch.querySelector && ch.querySelector('p')) return;
          ch.style.cssText =
            'position:absolute!important;opacity:0!important;' +
            'width:0!important;height:0!important;' +
            'pointer-events:none!important;overflow:hidden!important;';
        });
      });
    } catch (e) {}
  }

  [150, 400, 800, 1500, 3000].forEach(function (d) { setTimeout(run, d); });

  setTimeout(function () {
    try {
      var mo = new MutationObserver(function () { run(); });
      mo.observe(window.parent.document.body, { childList: true, subtree: true });
    } catch (e) {}
  }, 600);
})();
</script>
""",
        height=0,
        scrolling=False,
    )


# ─── Sidebar ─────────────────────────────────────────────────────────────────
tema.injetar_tema(usuario.get("tema", "claro"))
cabecalho.mostrar_cabecalho(usuario)

with st.sidebar:
    st.markdown("## Centro de Línguas")
    st.caption(f"Olá, **{usuario['nome']}**")
    st.caption(f"Perfil: {papel.capitalize()}")
    st.divider()

    opcoes_display = [f"{_ICONES.get(t, '•')}  {t}" for t in paginas_keys]
    selecao = st.radio("", opcoes_display, label_visibility="collapsed")
    pagina = paginas_keys[opcoes_display.index(selecao)]

    st.divider()
    if st.button("Sair", use_container_width=True):
        del st.session_state["usuario"]
        st.rerun()

# ─── JS (fora da sidebar, acessa o DOM via window.parent) ────────────────────
_injetar_nav_js()

# ─── Conteúdo principal ──────────────────────────────────────────────────────
paginas_disponiveis[pagina]()
