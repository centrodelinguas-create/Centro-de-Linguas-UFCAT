"""
ui/calendario.py

Calendário mensal: atividades, períodos letivos/matrícula, eventos, notícias e aniversários.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta

import streamlit as st
from sqlalchemy import select

from core.cadastros import criar_evento, excluir_evento, importar_feriados_ano, listar_eventos_ano, listar_eventos_mes
from database.conexao import Session
from database.models import Aluno, Usuario
from ui.icones import cor_status, icone_md

_MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]
_DIAS_SEMANA = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

_TIPOS_EVENTO = {
    "atividade":         ("Atividade",            "#34d399"),
    "periodo_matricula": ("Período de Matrícula",  "#60a5fa"),
    "periodo_letivo":    ("Período Letivo",        "#c084fc"),
    "evento":            ("Evento",                "#e879f9"),
    "noticia":           ("Notícia",               "#22d3ee"),
    "reuniao":           ("Reunião",               "#818cf8"),
    "feriado":           ("Feriado",               "#f87171"),
    "aula_especial":     ("Aula especial",         "#fbbf24"),
    "outro":             ("Outro",                 "#94a3b8"),
}

_TIPOS_PERIODO = {"periodo_matricula", "periodo_letivo"}


def _buscar_aniversarios(mes: int) -> dict[int, list[dict]]:
    resultado: dict[int, list[dict]] = {}
    with Session() as s:
        for a in s.scalars(
            select(Aluno)
            .where(Aluno.nascimento != None)  # noqa: E711
            .where(Aluno.status == "ativo")
            .order_by(Aluno.nome)
        ):
            if a.nascimento and a.nascimento.month == mes:
                resultado.setdefault(a.nascimento.day, []).append(
                    {"nome": a.nome, "tipo": "aluno"}
                )
        for f in s.scalars(
            select(Usuario)
            .where(Usuario.nascimento != None)  # noqa: E711
            .where(Usuario.ativo == True)  # noqa: E712
            .order_by(Usuario.nome)
        ):
            if f.nascimento and f.nascimento.month == mes:
                resultado.setdefault(f.nascimento.day, []).append(
                    {"nome": f.nome, "tipo": "funcionario"}
                )
    return resultado


def _buscar_eventos(ano: int, mes: int) -> dict[int, list[dict]]:
    """Retorna {dia: [...]} expandindo períodos em todos os dias cobertos no mês."""
    resultado: dict[int, list[dict]] = {}
    primeiro_do_mes = date(ano, mes, 1)
    ultimo_do_mes = date(ano, mes, calendar.monthrange(ano, mes)[1])

    with Session() as s:
        for e in listar_eventos_mes(s, ano, mes):
            data_fim_ev = e.data_fim if e.data_fim else e.data
            eh_periodo = e.data_fim is not None

            inicio_no_mes = max(e.data, primeiro_do_mes)
            fim_no_mes = min(data_fim_ev, ultimo_do_mes)

            d = inicio_no_mes
            while d <= fim_no_mes:
                resultado.setdefault(d.day, []).append({
                    "id": e.id,
                    "titulo": e.titulo,
                    "tipo": e.tipo,
                    "descricao": e.descricao or "",
                    "data_inicio": e.data,
                    "data_fim": e.data_fim,
                    "eh_periodo": eh_periodo,
                })
                d += timedelta(days=1)
    return resultado


def _ponto(cor: str) -> str:
    return (
        f"<span style='display:inline-block;width:7px;height:7px;"
        f"border-radius:50%;background:{cor};margin:0 1px;'></span>"
    )


def _eventos_unicos(eventos_por_dia: dict) -> list[dict]:
    """Remove duplicatas de períodos multi-dia; ordena por data_inicio."""
    vistos: set[int] = set()
    resultado = []
    for dia in sorted(eventos_por_dia.keys()):
        for ev in eventos_por_dia[dia]:
            if ev["id"] not in vistos:
                vistos.add(ev["id"])
                resultado.append(ev)
    return sorted(resultado, key=lambda e: e["data_inicio"])


def _card_evento(ev: dict, key_suffix: str) -> None:
    label, cor = _TIPOS_EVENTO.get(ev["tipo"], ("Outro", "#94a3b8"))
    data_str = ev["data_inicio"].strftime("%d/%m")
    if ev["data_fim"]:
        data_str += f" – {ev['data_fim'].strftime('%d/%m')}"
    c_info, c_btn = st.columns([5, 1])
    with c_info:
        st.markdown(
            f"<div style='padding:6px 0 6px 10px;border-left:3px solid {cor};margin:4px 0;'>"
            f"<strong>{data_str}</strong> &nbsp; {ev['titulo']} &nbsp;"
            f"<span style='color:{cor};font-size:11px;font-weight:600;'>{label}</span>"
            + (
                f"<br><span style='font-size:12px;color:var(--muted-foreground);'>{ev['descricao']}</span>"
                if ev["descricao"] else ""
            )
            + "</div>",
            unsafe_allow_html=True,
        )
    with c_btn:
        if st.button(icone_md("x"), key=f"del_{key_suffix}_{ev['id']}", help="Excluir"):
            with Session() as s:
                excluir_evento(s, ev["id"])
            st.rerun()


def mostrar() -> None:
    st.title("Calendário")
    st.divider()

    hoje = date.today()
    usuario_id = st.session_state.get("usuario", {}).get("id")

    c1, c2, _, _ = st.columns([1.2, 1, 1, 2])
    with c1:
        mes = st.selectbox(
            "Mês",
            list(range(1, 13)),
            index=hoje.month - 1,
            format_func=lambda m: _MESES[m - 1],
        )
    with c2:
        ano = int(st.number_input("Ano", min_value=2020, max_value=2035, value=hoje.year, step=1))

    aniversarios = _buscar_aniversarios(mes)
    eventos_por_dia = _buscar_eventos(ano, mes)

    # ── Notícias em destaque (acima do calendário) ────────────────────────────
    noticias_unicas: list[dict] = []
    vistos_n: set[int] = set()
    for dia in sorted(eventos_por_dia.keys()):
        for ev in eventos_por_dia[dia]:
            if ev["tipo"] == "noticia" and ev["id"] not in vistos_n:
                vistos_n.add(ev["id"])
                noticias_unicas.append(ev)

    if noticias_unicas:
        st.subheader(f"{icone_md('megaphone')} Notícias e Comunicados")
        for n in sorted(noticias_unicas, key=lambda e: e["data_inicio"]):
            data_str = n["data_inicio"].strftime("%d/%m/%Y")
            if n["data_fim"]:
                data_str += f" até {n['data_fim'].strftime('%d/%m/%Y')}"
            col_n, col_del = st.columns([10, 1])
            with col_n:
                corpo = f"**{n['titulo']}** &nbsp;·&nbsp; {data_str}"
                if n["descricao"]:
                    corpo += f"\n\n{n['descricao']}"
                st.info(corpo)
            with col_del:
                st.markdown("<div style='margin-top:14px;'></div>", unsafe_allow_html=True)
                if st.button(icone_md("x"), key=f"del_noticia_{n['id']}", help="Excluir notícia"):
                    with Session() as s:
                        excluir_evento(s, n["id"])
                    st.rerun()
        st.markdown("<br>", unsafe_allow_html=True)

    # ── Cabeçalho dias da semana ──────────────────────────────────────────────
    for i, dia_col in enumerate(st.columns(7)):
        dia_col.markdown(
            f"<div style='text-align:center;font-weight:600;color:var(--muted-foreground);"
            f"font-size:12px;padding:6px 0;letter-spacing:.06em;text-transform:uppercase;'>"
            f"{_DIAS_SEMANA[i]}</div>",
            unsafe_allow_html=True,
        )

    # ── Grade do mês ──────────────────────────────────────────────────────────
    for semana in calendar.monthcalendar(ano, mes):
        cols = st.columns(7)
        for i, dia in enumerate(semana):
            if dia == 0:
                cols[i].markdown("<div style='height:72px;'></div>", unsafe_allow_html=True)
                continue

            eh_hoje = (dia == hoje.day and mes == hoje.month and ano == hoje.year)

            if eh_hoje:
                estilo_num = (
                    "background:linear-gradient(135deg,#4facfe,#00f2fe);"
                    "border-radius:50%;width:40px;height:40px;line-height:40px;"
                    "margin:auto;color:white;font-weight:700;"
                    "box-shadow:0 4px 14px rgba(79,172,254,0.55);"
                )
            else:
                estilo_num = (
                    "width:40px;height:40px;line-height:40px;margin:auto;"
                    "color:var(--foreground);border-radius:50%;"
                )

            pontos = ""
            if dia in aniversarios:
                if any(p["tipo"] == "aluno" for p in aniversarios[dia]):
                    pontos += _ponto("#a855f7")
                if any(p["tipo"] == "funcionario" for p in aniversarios[dia]):
                    pontos += _ponto("#f97316")
            if dia in eventos_por_dia:
                tipos_vistos: set[str] = set()
                for ev in eventos_por_dia[dia]:
                    if ev["tipo"] not in tipos_vistos:
                        tipos_vistos.add(ev["tipo"])
                        cor = _TIPOS_EVENTO.get(ev["tipo"], ("", "#94a3b8"))[1]
                        pontos += _ponto(cor)

            # Barras coloridas para períodos
            barras = ""
            if dia in eventos_por_dia:
                tipos_periodo: set[str] = set()
                for ev in eventos_por_dia[dia]:
                    if ev["eh_periodo"] and ev["tipo"] not in tipos_periodo:
                        tipos_periodo.add(ev["tipo"])
                        cor = _TIPOS_EVENTO.get(ev["tipo"], ("", "#94a3b8"))[1]
                        barras += (
                            f"<div style='height:3px;border-radius:2px;"
                            f"background:{cor};opacity:0.75;margin:1px 4px;'></div>"
                        )

            indicador = (
                f"<div style='text-align:center;margin-top:2px;'>{pontos}</div>"
                if pontos else ""
            )

            cols[i].markdown(
                f"<div style='text-align:center;'>"
                f"<div style='{estilo_num}'>{dia}</div>"
                f"{indicador}"
                f"{barras}"
                f"</div>",
                unsafe_allow_html=True,
            )

    # ── Legenda ───────────────────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    itens_legenda = [
        ("#a855f7", "Aniversário (aluno)"),
        ("#f97316", "Aniversário (funcionário)"),
    ] + [(cor, label) for _, (label, cor) in _TIPOS_EVENTO.items()]

    legenda_html = (
        "<div style='display:flex;flex-wrap:wrap;gap:12px;align-items:center;font-size:12px;"
        "color:var(--muted-foreground);'>"
    )
    for cor, label in itens_legenda:
        legenda_html += (
            f"<span><span style='display:inline-block;width:9px;height:9px;border-radius:50%;"
            f"background:{cor};margin-right:5px;vertical-align:middle;'></span>{label}</span>"
        )
    legenda_html += "</div>"
    st.markdown(legenda_html, unsafe_allow_html=True)

    st.divider()

    # ── Painel inferior: aniversários | agenda ────────────────────────────────
    col_aniv, col_agenda = st.columns(2)

    with col_aniv:
        st.subheader(f"{icone_md('cake')} Aniversários — {_MESES[mes - 1]}")
        if not aniversarios:
            st.caption("Nenhum aniversário registrado neste mês.")
        else:
            if hoje.month == mes and hoje.day in aniversarios:
                for p in aniversarios[hoje.day]:
                    tipo_label = "Aluno" if p["tipo"] == "aluno" else "Funcionário"
                    st.success(f"{icone_md('cake')} **{p['nome']}** — {tipo_label} *(hoje!)*")
            for dia in sorted(aniversarios.keys()):
                if hoje.month == mes and dia == hoje.day:
                    continue
                for p in aniversarios[dia]:
                    cor = "#a855f7" if p["tipo"] == "aluno" else "#f97316"
                    tipo_label = "Aluno" if p["tipo"] == "aluno" else "Funcionário"
                    st.markdown(
                        f"<div style='padding:6px 0 6px 10px;border-left:3px solid {cor};margin:4px 0;'>"
                        f"<strong>{dia:02d}/{mes:02d}</strong> &nbsp; {p['nome']} &nbsp;"
                        f"<span style='color:{cor};font-size:12px;'>{tipo_label}</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

    with col_agenda:
        st.subheader(f"{icone_md('calendar_days')} Agenda — {_MESES[mes - 1]}")

        todos = _eventos_unicos(eventos_por_dia)
        nao_noticias = [e for e in todos if e["tipo"] != "noticia"]

        # Períodos em destaque
        periodos = [e for e in nao_noticias if e["eh_periodo"]]
        if periodos:
            st.markdown("**Períodos ativos**")
            for ev in periodos:
                _card_evento(ev, "periodo")
            st.markdown("<br>", unsafe_allow_html=True)

        # Demais eventos/atividades
        outros = [e for e in nao_noticias if not e["eh_periodo"]]
        if outros:
            if periodos:
                st.markdown("**Eventos e atividades**")
            for ev in outros:
                _card_evento(ev, "ev")

        if not nao_noticias:
            st.caption("Nenhum evento cadastrado neste mês.")

    st.divider()

    # ── Formulário: adicionar atividade / período / evento / notícia ──────────
    st.subheader("＋ Adicionar ao calendário")

    tipos_keys = list(_TIPOS_EVENTO.keys())
    tipos_labels = [_TIPOS_EVENTO[k][0] for k in tipos_keys]

    col_f1, col_f2 = st.columns([1, 2])
    with col_f1:
        tipo_idx = st.selectbox(
            "Tipo *",
            range(len(tipos_labels)),
            format_func=lambda i: tipos_labels[i],
            key="cal_tipo",
        )
    with col_f2:
        titulo_ev = st.text_input("Título *", key="cal_titulo", placeholder="Ex.: Inscrições abertas, Recesso escolar…")

    tipo_selecionado = tipos_keys[tipo_idx]
    eh_periodo_tipo = tipo_selecionado in _TIPOS_PERIODO

    col_d1, col_d2 = st.columns(2)
    with col_d1:
        data_ev = st.date_input(
            "Data início *",
            value=date(ano, mes, 1),
            format="DD/MM/YYYY",
            key="cal_data",
        )
    with col_d2:
        mostrar_fim = eh_periodo_tipo or st.checkbox(
            "Definir data de fim",
            key="cal_tem_fim",
            help="Marque para eventos que se estendem por vários dias",
        )
        if mostrar_fim:
            data_fim_ev = st.date_input(
                "Data fim *" if eh_periodo_tipo else "Data fim",
                value=data_ev,
                format="DD/MM/YYYY",
                key="cal_data_fim",
            )
        else:
            data_fim_ev = None

    descricao_ev = st.text_area(
        "Descrição (opcional)",
        height=72,
        key="cal_descricao",
        placeholder="Detalhes adicionais…",
    )

    if st.button("Salvar", type="primary", key="cal_salvar"):
        if not titulo_ev.strip():
            st.error("O título é obrigatório.")
        elif data_fim_ev and data_fim_ev < data_ev:
            st.error("A data fim não pode ser anterior à data início.")
        else:
            with Session() as s:
                criar_evento(
                    s,
                    titulo=titulo_ev.strip(),
                    data=data_ev,
                    tipo=tipo_selecionado,
                    descricao=descricao_ev.strip() or None,
                    data_fim=data_fim_ev,
                    criado_por_id=usuario_id,
                )
            st.success(f"{tipos_labels[tipo_idx]} adicionado(a) com sucesso!")
            st.rerun()

    st.divider()

    # ── Importar feriados automaticamente ─────────────────────────────────────
    st.subheader(f"{icone_md('download')} Importar feriados")
    st.caption(
        "Busca na internet os feriados nacionais, do estado de Goiás e do "
        "município de Catalão-GO para o ano selecionado. Duplicatas são ignoradas."
    )

    col_imp, col_res = st.columns([1, 2])
    with col_imp:
        if st.button(
            f"Importar feriados de {ano}",
            key="cal_importar_feriados",
            type="secondary",
        ):
            with st.spinner("Buscando feriados na internet…"):
                try:
                    with Session() as s:
                        resultado = importar_feriados_ano(s, ano, usuario_id)
                    st.session_state["_import_result"] = resultado
                    st.session_state["_import_ano"] = ano
                    st.rerun()
                except Exception as exc:
                    st.error(f"Erro ao importar: {exc}")

    with col_res:
        if st.session_state.get("_import_ano") == ano and "_import_result" in st.session_state:
            r = st.session_state["_import_result"]
            if r["importados"] > 0:
                st.success(
                    f"{icone_md('circle_check', cor=cor_status('verde'))} "
                    f"{r['importados']} feriado(s) importado(s) · "
                    f"{r['ja_existiam']} já existiam no banco."
                )
            else:
                st.info(f"Todos os feriados de {ano} já estavam cadastrados ({r['ja_existiam']} encontrados).")

    st.divider()

    # ── Gerenciar / excluir eventos do ano ────────────────────────────────────
    with st.expander(f"{icone_md('trash_2')} Gerenciar eventos de {ano}", expanded=False):
        with Session() as s:
            todos_ano = listar_eventos_ano(s, ano)

        if not todos_ano:
            st.caption(f"Nenhum evento cadastrado em {ano}.")
        else:
            # Filtro por tipo
            opcoes_tipo = ["Todos os tipos"] + [_TIPOS_EVENTO[k][0] for k in _TIPOS_EVENTO]
            col_ft, col_cnt = st.columns([2, 3])
            filtro_tipo = col_ft.selectbox("Filtrar por tipo", opcoes_tipo, key="ger_filtro")

            if filtro_tipo == "Todos os tipos":
                lista = todos_ano
            else:
                tipo_key = next(k for k, (lbl, _) in _TIPOS_EVENTO.items() if lbl == filtro_tipo)
                lista = [e for e in todos_ano if e.tipo == tipo_key]

            col_cnt.markdown(
                f"<div style='padding-top:28px;color:var(--muted-foreground);font-size:13px;'>"
                f"{len(lista)} evento(s)</div>",
                unsafe_allow_html=True,
            )

            if not lista:
                st.caption("Nenhum evento encontrado para este filtro.")
            else:
                mes_exibido: int | None = None
                for ev in lista:
                    if ev.data.month != mes_exibido:
                        mes_exibido = ev.data.month
                        st.markdown(f"**— {_MESES[mes_exibido - 1]} —**")

                    label, cor = _TIPOS_EVENTO.get(ev.tipo, ("Outro", "#94a3b8"))
                    data_str = ev.data.strftime("%d/%m")
                    if ev.data_fim:
                        data_str += f" – {ev.data_fim.strftime('%d/%m')}"

                    col_i, col_d = st.columns([6, 1])
                    with col_i:
                        st.markdown(
                            f"<div style='padding:5px 0 5px 8px;border-left:3px solid {cor};"
                            f"margin:2px 0;font-size:14px;'>"
                            f"<strong>{data_str}</strong> &nbsp; {ev.titulo} &nbsp;"
                            f"<span style='color:{cor};font-size:11px;'>{label}</span>"
                            + (
                                f"<br><span style='font-size:11px;color:var(--muted-foreground);'>"
                                f"{ev.descricao}</span>"
                                if ev.descricao else ""
                            )
                            + "</div>",
                            unsafe_allow_html=True,
                        )
                    with col_d:
                        if st.button(icone_md("x"), key=f"ger_del_{ev.id}", help="Excluir"):
                            with Session() as s:
                                excluir_evento(s, ev.id)
                            st.rerun()
