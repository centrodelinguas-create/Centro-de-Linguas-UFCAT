"""
core/contratos.py

Preenchimento dos modelos oficiais de contrato (pasta "1 - MODELO DE
CONTRATO") a partir dos dados de uma ou mais matrículas do mesmo aluno.

Os modelos são arquivos .docx reais usados pela secretaria — este módulo
não reescreve o texto do contrato, apenas localiza o arquivo certo (por
tipo, com/sem matrícula, nº de cursos e forma de pagamento) e completa os
campos em branco (CONTRATANTE, RG, CPF, PESSOA BENEFICIADA, HORÁRIO etc.)
e o dia da assinatura, preservando todo o restante do documento.
"""

from __future__ import annotations

import io
import re
import unicodedata
from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

from database.models import Matricula

_PASTA_BASE = Path(__file__).resolve().parent.parent / "1 - MODELO DE CONTRATO"

_TIPOS_PASTA = {
    "interno": "Interno",
    "interno_letras": "Interno - LETRAS",
    "externo": "Externo",
}

_TIPOS_ESPECIAIS = {
    "bolsista_funcionarios": _PASTA_BASE / "Bolsistas" / "BOLSISTA FUNCIONÁRIOS -.docx",
    "bolsista_prpe": _PASTA_BASE / "Bolsistas" / "BOLSISTA PRPE -.docx",
    "vip": _PASTA_BASE / "Advanced 4 - VIP" / "Contrato VIP.docx",
}

TIPOS_CONTRATO = [
    ("interno", "Interno"),
    ("interno_letras", "Interno - LETRAS"),
    ("externo", "Externo"),
    ("bolsista_funcionarios", "Bolsista — Funcionários"),
    ("bolsista_prpe", "Bolsista — PRPE"),
    ("vip", "VIP (Advanced 4)"),
]

MAX_CURSOS_POR_CONTRATO = 4


def _normaliza(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return texto.lower()


def localizar_contrato_padrao(
    tipo: str, com_matricula: bool, n_cursos: int, pagamento: str
) -> Path:
    """Localiza o arquivo .docx do modelo para tipos com variações
    (Interno, Interno - LETRAS, Externo), por nº de cursos e pagamento."""
    if tipo not in _TIPOS_PASTA:
        raise ValueError(f"Tipo de contrato '{tipo}' não tem variações de com/sem matrícula.")

    pasta_tipo = _PASTA_BASE / _TIPOS_PASTA[tipo]
    pasta_matricula = pasta_tipo / ("Com Matrícula" if com_matricula else "Sem Matrícula")
    if not pasta_matricula.is_dir():
        raise FileNotFoundError(f"Pasta de modelos não encontrada: {pasta_matricula}")

    for arquivo in pasta_matricula.rglob("*.docx"):
        if arquivo.name.startswith("~$"):
            continue
        norm = _normaliza(arquivo.stem)
        m = re.search(r"(\d)\s*cursos?", norm)
        if not m or int(m.group(1)) != n_cursos:
            continue
        pagamento_ok = (pagamento == "a_vista" and "a vista" in norm) or (
            pagamento == "parcelado" and "parcelado" in norm
        )
        if pagamento_ok:
            return arquivo

    raise FileNotFoundError(
        f"Nenhum modelo encontrado para {tipo}, "
        f"{'com' if com_matricula else 'sem'} matrícula, {n_cursos} curso(s), "
        f"pagamento {'à vista' if pagamento == 'a_vista' else 'parcelado'}."
    )


def localizar_contrato_especial(tipo: str) -> Path:
    """Localiza o arquivo .docx para tipos sem variações (Bolsista, VIP)."""
    if tipo not in _TIPOS_ESPECIAIS:
        raise ValueError(f"Tipo de contrato especial desconhecido: {tipo}")
    caminho = _TIPOS_ESPECIAIS[tipo]
    if not caminho.exists():
        raise FileNotFoundError(f"Modelo não encontrado: {caminho}")
    return caminho


def _celulas_unicas(row) -> list:
    """As colunas de uma linha com células mescladas repetem o mesmo
    objeto de célula; aqui deduplicamos preservando a ordem."""
    unicas = []
    for cell in row.cells:
        if not unicas or unicas[-1]._tc is not cell._tc:
            unicas.append(cell)
    return unicas


def _tabela_campos(doc):
    """Localiza (recursivamente, incluindo tabelas aninhadas em células)
    a tabela cuja primeira célula é o rótulo 'CONTRATANTE:'."""

    def busca(tabelas):
        for tabela in tabelas:
            primeira = tabela.rows[0].cells[0].text.strip().upper()
            if primeira.startswith("CONTRATANTE"):
                return tabela
            for row in tabela.rows:
                for cell in row.cells:
                    if cell.tables:
                        achou = busca(cell.tables)
                        if achou is not None:
                            return achou
        return None

    tabela = busca(doc.tables)
    if tabela is None:
        raise ValueError(
            "Este modelo de contrato não tem a tabela de campos esperada (CONTRATANTE...)."
        )
    return tabela


def _normaliza_rotulo(texto: str) -> str:
    """Retorna o rótulo normalizado (sem acento, maiúsculo) se a célula
    ainda estiver vazia (termina em ':'); string vazia caso já tenha
    conteúdo preenchido (para não sobrescrever nada do modelo)."""
    texto = texto.strip()
    if not texto.endswith(":"):
        return ""
    texto = texto[:-1].strip().rstrip(".").strip()
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return texto.upper()


def _preencher_celula(cell, valor: str) -> None:
    if not valor:
        return
    paragrafo = cell.paragraphs[-1]
    if paragrafo.runs:
        paragrafo.runs[-1].text += valor
    else:
        paragrafo.add_run(valor)


def _descricao_horario(matricula: Matricula) -> str | None:
    turma = matricula.turma
    curso = turma.curso if turma else None
    if not curso:
        return None
    desc = f"{curso.idioma} — {curso.nivel}"
    if turma.dias_horario:
        desc += f" · {turma.dias_horario}"
    return desc


_PADRAO_BENEFICIARIO = re.compile(r"^PESSOA BENEFICIADA(?:\s+(\d+))?$")


def _indice_beneficiario(rotulo: str) -> int | None:
    """Extrai o índice (0-based) de um rótulo 'PESSOA BENEFICIADA' (curso
    único, sempre o beneficiário 0) ou 'PESSOA BENEFICIADA N' (contratos
    multi-curso, um rótulo por curso/pessoa selecionado)."""
    m = _PADRAO_BENEFICIARIO.match(rotulo)
    if not m:
        return None
    return int(m.group(1)) - 1 if m.group(1) else 0


def _preencher_tabela_campos(tabela, matriculas: list[Matricula]) -> None:
    """Preenche CONTRATANTE/RG/CPF/etc. com os dados do primeiro aluno
    selecionado (o contratante é único por contrato), e cada 'PESSOA
    BENEFICIADA N' / 'data de nasc' com o aluno da N-ésima matrícula
    selecionada — que pode ser o mesmo aluno (várias matrículas) ou uma
    pessoa diferente por curso (contrato familiar)."""
    contratante = matriculas[0].aluno
    horario_texto = "; ".join(
        d for d in (_descricao_horario(m) for m in matriculas) if d
    )

    indice_beneficiario = 0
    for row in tabela.rows:
        for cell in _celulas_unicas(row):
            rotulo = _normaliza_rotulo(cell.text)
            if not rotulo:
                continue

            idx = _indice_beneficiario(rotulo)
            if idx is not None:
                indice_beneficiario = idx
                if indice_beneficiario < len(matriculas):
                    _preencher_celula(cell, matriculas[indice_beneficiario].aluno.nome)
                continue

            if rotulo == "CONTRATANTE":
                _preencher_celula(cell, contratante.nome_contratante or contratante.nome)
            elif rotulo == "RG":
                _preencher_celula(cell, contratante.rg_contratante or "")
            elif rotulo == "CPF":
                _preencher_celula(cell, contratante.cpf_contratante or "")
            elif rotulo == "ENDERECO":
                _preencher_celula(cell, contratante.endereco_contratante or "")
            elif rotulo.startswith("CIDADE"):
                _preencher_celula(cell, contratante.cidade_estado_contratante or "")
            elif rotulo == "TELEFONE":
                _preencher_celula(cell, contratante.telefone_contratante or "")
            elif rotulo in ("E-MAIL", "EMAIL"):
                _preencher_celula(cell, contratante.email_contratante or "")
            elif rotulo.startswith("DATA DE NASC"):
                if indice_beneficiario < len(matriculas):
                    nasc = matriculas[indice_beneficiario].aluno.nascimento
                    _preencher_celula(cell, nasc.strftime("%d/%m/%Y") if nasc else "")
            elif rotulo == "HORARIO":
                _preencher_celula(cell, horario_texto)
            elif rotulo.startswith("SITUACAO DO MATERIAL"):
                _preencher_celula(cell, contratante.situacao_material or "")


_PADRAO_DATA_ASSINATURA = re.compile(
    r"^(Catal[aã]o,\s*)(?:xx|\d{1,2})(\s+de\s+.+?\s+de\s+\d{4}\.)$", re.IGNORECASE
)


def _atualizar_dia_assinatura(doc, dia_assinatura: date) -> bool:
    for paragrafo in doc.paragraphs:
        m = _PADRAO_DATA_ASSINATURA.match(paragrafo.text.strip())
        if m:
            novo_texto = f"{m.group(1)}{dia_assinatura.day:02d}{m.group(2)}"
            runs = paragrafo.runs
            if runs:
                runs[0].text = novo_texto
                for r in runs[1:]:
                    r.text = ""
            else:
                paragrafo.add_run(novo_texto)
            return True
    return False


def gerar_contrato(
    sessao: Session,
    matricula_ids: list[int],
    tipo: str,
    *,
    com_matricula: bool | None = None,
    pagamento: str | None = None,
    dia_assinatura: date | None = None,
) -> bytes:
    """Preenche o modelo de contrato correspondente e devolve os bytes do .docx."""
    from docx import Document

    if not matricula_ids:
        raise ValueError("Selecione ao menos uma matrícula.")

    matriculas = []
    for mid in matricula_ids:
        m = sessao.get(Matricula, mid)
        if m is None:
            raise ValueError(f"Matrícula id={mid} não encontrada.")
        matriculas.append(m)

    n_cursos = len(matriculas)
    if n_cursos > MAX_CURSOS_POR_CONTRATO:
        raise ValueError(f"Um contrato aceita no máximo {MAX_CURSOS_POR_CONTRATO} cursos.")

    if tipo in _TIPOS_PASTA:
        if com_matricula is None or pagamento not in ("a_vista", "parcelado"):
            raise ValueError("Selecione 'com/sem matrícula' e a forma de pagamento.")
        caminho = localizar_contrato_padrao(tipo, com_matricula, n_cursos, pagamento)
    else:
        if n_cursos != 1:
            raise ValueError("Este tipo de contrato aceita apenas 1 curso.")
        caminho = localizar_contrato_especial(tipo)

    doc = Document(caminho)
    tabela = _tabela_campos(doc)
    _preencher_tabela_campos(tabela, matriculas)
    _atualizar_dia_assinatura(doc, dia_assinatura or date.today())

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def nome_arquivo_contrato(aluno_nome: str, extensao: str = "docx") -> str:
    base = "".join(c for c in aluno_nome if c.isalnum() or c == " ").strip().replace(" ", "_")
    return f"contrato_{base}.{extensao}"
