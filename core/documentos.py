"""
core/documentos.py

Geração de documentos (Word e PDF) para matrículas — comprovante que pode
ser baixado após a matrícula ser feita, ou a qualquer momento a partir da
lista de matrículas.
"""

from __future__ import annotations

import io
from datetime import date

from sqlalchemy.orm import Session

from database.models import Matricula

NOME_ESCOLA = "Centro de Línguas"


def _dados_matricula(sessao: Session, matricula_id: int) -> dict:
    matricula = sessao.get(Matricula, matricula_id)
    if matricula is None:
        raise ValueError(f"Matrícula id={matricula_id} não encontrada.")

    aluno = matricula.aluno
    turma = matricula.turma
    curso = turma.curso if turma else None
    professor = turma.professor if turma else None

    return {
        "id": matricula.id,
        "data": matricula.data,
        "status": matricula.status,
        "valor_acordado": matricula.valor_acordado,
        "aluno_nome": aluno.nome if aluno else "?",
        "aluno_nascimento": aluno.nascimento if aluno else None,
        "contratante_nome": aluno.nome_contratante if aluno else None,
        "contratante_rg": aluno.rg_contratante if aluno else None,
        "contratante_cpf": aluno.cpf_contratante if aluno else None,
        "contratante_endereco": aluno.endereco_contratante if aluno else None,
        "contratante_cidade_estado": aluno.cidade_estado_contratante if aluno else None,
        "contratante_telefone": aluno.telefone_contratante if aluno else None,
        "contratante_email": aluno.email_contratante if aluno else None,
        "curso_idioma": curso.idioma if curso else "?",
        "curso_nivel": curso.nivel if curso else "?",
        "curso_carga_horaria": curso.carga_horaria if curso else None,
        "turma_dias_horario": turma.dias_horario if turma else None,
        "turma_sala": turma.sala if turma else None,
        "professor_nome": professor.nome if professor else None,
    }


def _fmt_data(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


def _fmt_valor(v) -> str:
    return f"R$ {v:.2f}" if v is not None else "—"


_STATUS_LABEL = {"ativa": "Ativa", "cancelada": "Cancelada", "concluida": "Concluída"}


def nome_arquivo_matricula(matricula_id: int, aluno_nome: str, extensao: str) -> str:
    base = "".join(c for c in aluno_nome if c.isalnum() or c == " ").strip().replace(" ", "_")
    return f"matricula_{matricula_id}_{base}.{extensao}"


def gerar_docx_matricula(sessao: Session, matricula_id: int) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    d = _dados_matricula(sessao, matricula_id)

    doc = Document()

    titulo = doc.add_heading(NOME_ESCOLA, level=1)
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitulo = doc.add_heading("Comprovante de Matrícula", level=2)
    subtitulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(f"Emitido em {_fmt_data(date.today())}").alignment = WD_ALIGN_PARAGRAPH.CENTER

    def secao(nome_secao: str) -> None:
        doc.add_heading(nome_secao, level=3)

    def campo(rotulo: str, valor: str) -> None:
        p = doc.add_paragraph()
        run_rotulo = p.add_run(f"{rotulo}: ")
        run_rotulo.bold = True
        p.add_run(valor)

    secao("Aluno")
    campo("Nome", d["aluno_nome"])
    campo("Data de nascimento", _fmt_data(d["aluno_nascimento"]))

    if d["contratante_nome"]:
        secao("Contratante")
        campo("Nome", d["contratante_nome"])
        if d["contratante_cpf"]:
            campo("CPF", d["contratante_cpf"])
        if d["contratante_rg"]:
            campo("RG", d["contratante_rg"])
        if d["contratante_endereco"]:
            campo("Endereço", d["contratante_endereco"])
        if d["contratante_cidade_estado"]:
            campo("Cidade/UF", d["contratante_cidade_estado"])
        if d["contratante_telefone"]:
            campo("Telefone", d["contratante_telefone"])
        if d["contratante_email"]:
            campo("E-mail", d["contratante_email"])

    secao("Curso e turma")
    campo("Curso", f"{d['curso_idioma']} — {d['curso_nivel']}")
    if d["curso_carga_horaria"]:
        campo("Carga horária", f"{d['curso_carga_horaria']}h")
    if d["turma_dias_horario"]:
        campo("Horário", d["turma_dias_horario"])
    if d["turma_sala"]:
        campo("Sala", d["turma_sala"])
    if d["professor_nome"]:
        campo("Professor(a)", d["professor_nome"])

    secao("Matrícula")
    campo("Número", str(d["id"]))
    campo("Data da matrícula", _fmt_data(d["data"]))
    campo("Valor mensal acordado", _fmt_valor(d["valor_acordado"]))
    campo("Status", _STATUS_LABEL.get(d["status"], d["status"]))

    doc.add_paragraph()
    doc.add_paragraph()
    linha_assinatura = doc.add_paragraph("_" * 40)
    linha_assinatura.alignment = WD_ALIGN_PARAGRAPH.CENTER
    assinatura = doc.add_paragraph(d["contratante_nome"] or d["aluno_nome"])
    assinatura.alignment = WD_ALIGN_PARAGRAPH.CENTER
    assinatura.runs[0].font.size = Pt(10)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def gerar_pdf_matricula(sessao: Session, matricula_id: int) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    d = _dados_matricula(sessao, matricula_id)

    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle(
        "TituloEscola", parent=estilos["Title"], fontSize=18, spaceAfter=2,
    )
    estilo_subtitulo = ParagraphStyle(
        "Subtitulo", parent=estilos["Heading2"], alignment=1, spaceAfter=4,
    )
    estilo_emitido = ParagraphStyle(
        "Emitido", parent=estilos["Normal"], alignment=1, spaceAfter=16, textColor="#555555",
    )
    estilo_secao = ParagraphStyle(
        "Secao", parent=estilos["Heading3"], spaceBefore=12, spaceAfter=4,
    )
    estilo_campo = ParagraphStyle(
        "Campo", parent=estilos["Normal"], spaceAfter=2,
    )
    estilo_assinatura = ParagraphStyle(
        "Assinatura", parent=estilos["Normal"], alignment=1,
    )

    conteudo = []
    conteudo.append(Paragraph(NOME_ESCOLA, estilo_titulo))
    conteudo.append(Paragraph("Comprovante de Matrícula", estilo_subtitulo))
    conteudo.append(Paragraph(f"Emitido em {_fmt_data(date.today())}", estilo_emitido))

    def secao(nome_secao: str) -> None:
        conteudo.append(Paragraph(nome_secao, estilo_secao))

    def campo(rotulo: str, valor: str) -> None:
        conteudo.append(Paragraph(f"<b>{rotulo}:</b> {valor}", estilo_campo))

    secao("Aluno")
    campo("Nome", d["aluno_nome"])
    campo("Data de nascimento", _fmt_data(d["aluno_nascimento"]))

    if d["contratante_nome"]:
        secao("Contratante")
        campo("Nome", d["contratante_nome"])
        if d["contratante_cpf"]:
            campo("CPF", d["contratante_cpf"])
        if d["contratante_rg"]:
            campo("RG", d["contratante_rg"])
        if d["contratante_endereco"]:
            campo("Endereço", d["contratante_endereco"])
        if d["contratante_cidade_estado"]:
            campo("Cidade/UF", d["contratante_cidade_estado"])
        if d["contratante_telefone"]:
            campo("Telefone", d["contratante_telefone"])
        if d["contratante_email"]:
            campo("E-mail", d["contratante_email"])

    secao("Curso e turma")
    campo("Curso", f"{d['curso_idioma']} — {d['curso_nivel']}")
    if d["curso_carga_horaria"]:
        campo("Carga horária", f"{d['curso_carga_horaria']}h")
    if d["turma_dias_horario"]:
        campo("Horário", d["turma_dias_horario"])
    if d["turma_sala"]:
        campo("Sala", d["turma_sala"])
    if d["professor_nome"]:
        campo("Professor(a)", d["professor_nome"])

    secao("Matrícula")
    campo("Número", str(d["id"]))
    campo("Data da matrícula", _fmt_data(d["data"]))
    campo("Valor mensal acordado", _fmt_valor(d["valor_acordado"]))
    campo("Status", _STATUS_LABEL.get(d["status"], d["status"]))

    conteudo.append(Spacer(1, 2 * cm))
    conteudo.append(Paragraph("_" * 40, estilo_assinatura))
    conteudo.append(Paragraph(d["contratante_nome"] or d["aluno_nome"], estilo_assinatura))

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, topMargin=2 * cm, bottomMargin=2 * cm).build(conteudo)
    return buffer.getvalue()
