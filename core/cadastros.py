"""
core/cadastros.py

CRUD de Aluno. Toda função recebe uma Session aberta pelo chamador —
nunca abre sessão aqui, para manter controle de transação na camada acima.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from database.models import Aluno, Curso, Evento, Matricula, Turma, Usuario

STATUSES_VALIDOS = {"ativo", "trancado", "concluido", "desistente"}
TEMAS_VALIDOS = {"claro", "escuro"}

# Carrega curso + professor junto com a turma, evitando uma query extra por
# turma (N+1) quando a UI acessa t.curso / t.professor numa listagem.
_RELACOES_TURMA = (selectinload(Turma.curso), selectinload(Turma.professor))

# Carrega matrículas -> turma -> curso junto com o aluno, evitando uma query
# extra por aluno (N+1) quando a UI mostra as turmas ativas de cada um.
_RELACOES_ALUNO = (
    selectinload(Aluno.matriculas).selectinload(Matricula.turma).selectinload(Turma.curso),
)

AVATARS_DIR = Path(__file__).resolve().parent.parent / "avatars"


def criar_aluno(
    sessao: Session,
    nome: str,
    nascimento: date | None = None,
    nome_contratante: str | None = None,
    rg_contratante: str | None = None,
    cpf_contratante: str | None = None,
    endereco_contratante: str | None = None,
    cidade_estado_contratante: str | None = None,
    telefone_contratante: str | None = None,
    email_contratante: str | None = None,
    situacao_material: str | None = None,
) -> Aluno:
    aluno = Aluno(
        nome=nome,
        nascimento=nascimento,
        nome_contratante=nome_contratante,
        rg_contratante=rg_contratante,
        cpf_contratante=cpf_contratante,
        endereco_contratante=endereco_contratante,
        cidade_estado_contratante=cidade_estado_contratante,
        telefone_contratante=telefone_contratante,
        email_contratante=email_contratante,
        situacao_material=situacao_material,
    )
    sessao.add(aluno)
    sessao.commit()
    sessao.refresh(aluno)
    return aluno


def listar_alunos(sessao: Session, status: str | None = None) -> list[Aluno]:
    stmt = select(Aluno).options(*_RELACOES_ALUNO).order_by(Aluno.nome)
    if status:
        stmt = stmt.where(Aluno.status == status)
    return list(sessao.scalars(stmt))


def buscar_aluno(sessao: Session, aluno_id: int) -> Aluno | None:
    return sessao.get(Aluno, aluno_id, options=_RELACOES_ALUNO)


def atualizar_aluno(sessao: Session, aluno_id: int, **campos) -> Aluno:
    aluno = sessao.get(Aluno, aluno_id)
    if aluno is None:
        raise ValueError(f"Aluno id={aluno_id} não encontrado.")
    campos_permitidos = {
        "nome", "nascimento",
        "nome_contratante", "rg_contratante", "cpf_contratante",
        "endereco_contratante", "cidade_estado_contratante",
        "telefone_contratante", "email_contratante",
        "situacao_material", "status",
    }
    for campo, valor in campos.items():
        if campo not in campos_permitidos:
            raise ValueError(f"Campo '{campo}' não pode ser alterado por esta função.")
        if campo == "status" and valor not in STATUSES_VALIDOS:
            raise ValueError(f"Status '{valor}' inválido. Use: {STATUSES_VALIDOS}")
        setattr(aluno, campo, valor)
    sessao.commit()
    sessao.refresh(aluno)
    return aluno


def excluir_aluno(sessao: Session, aluno_id: int) -> None:
    aluno = sessao.get(Aluno, aluno_id)
    if aluno is None:
        raise ValueError(f"Aluno id={aluno_id} não encontrado.")
    sessao.delete(aluno)
    sessao.commit()


# ─── CURSOS ──────────────────────────────────────────────────────────────────

_CAMPOS_CURSO = {"idioma", "nivel", "carga_horaria", "mensalidade"}


def criar_curso(
    sessao: Session,
    idioma: str,
    nivel: str,
    carga_horaria: int | None = None,
    mensalidade: Decimal = Decimal("0"),
) -> Curso:
    curso = Curso(idioma=idioma, nivel=nivel, carga_horaria=carga_horaria, mensalidade=mensalidade)
    sessao.add(curso)
    sessao.commit()
    sessao.refresh(curso)
    return curso


def listar_cursos(sessao: Session) -> list[Curso]:
    return list(sessao.scalars(select(Curso).order_by(Curso.idioma, Curso.nivel)))


def buscar_curso(sessao: Session, curso_id: int) -> Curso | None:
    return sessao.get(Curso, curso_id)


def atualizar_curso(sessao: Session, curso_id: int, **campos) -> Curso:
    curso = sessao.get(Curso, curso_id)
    if curso is None:
        raise ValueError(f"Curso id={curso_id} não encontrado.")
    for campo, valor in campos.items():
        if campo not in _CAMPOS_CURSO:
            raise ValueError(f"Campo '{campo}' não pode ser alterado.")
        setattr(curso, campo, valor)
    sessao.commit()
    sessao.refresh(curso)
    return curso


def excluir_curso(sessao: Session, curso_id: int) -> None:
    curso = sessao.get(Curso, curso_id)
    if curso is None:
        raise ValueError(f"Curso id={curso_id} não encontrado.")
    sessao.delete(curso)
    sessao.commit()


# ─── TURMAS ──────────────────────────────────────────────────────────────────

_CAMPOS_TURMA = {"curso_id", "professor_id", "dias_horario", "sala", "inicio", "fim", "vagas"}


def criar_turma(
    sessao: Session,
    curso_id: int,
    professor_id: int,
    dias_horario: str | None = None,
    sala: str | None = None,
    inicio: date | None = None,
    fim: date | None = None,
    vagas: int | None = None,
) -> Turma:
    turma = Turma(
        curso_id=curso_id,
        professor_id=professor_id,
        dias_horario=dias_horario,
        sala=sala,
        inicio=inicio,
        fim=fim,
        vagas=vagas,
    )
    sessao.add(turma)
    sessao.commit()
    sessao.refresh(turma)
    return turma


def listar_turmas(sessao: Session, curso_id: int | None = None) -> list[Turma]:
    stmt = select(Turma).options(*_RELACOES_TURMA).order_by(Turma.id)
    if curso_id:
        stmt = stmt.where(Turma.curso_id == curso_id)
    return list(sessao.scalars(stmt))


def buscar_turma(sessao: Session, turma_id: int) -> Turma | None:
    return sessao.get(Turma, turma_id, options=_RELACOES_TURMA)


def atualizar_turma(sessao: Session, turma_id: int, **campos) -> Turma:
    turma = sessao.get(Turma, turma_id)
    if turma is None:
        raise ValueError(f"Turma id={turma_id} não encontrada.")
    for campo, valor in campos.items():
        if campo not in _CAMPOS_TURMA:
            raise ValueError(f"Campo '{campo}' não pode ser alterado.")
        setattr(turma, campo, valor)
    sessao.commit()
    sessao.refresh(turma)
    return turma


def excluir_turma(sessao: Session, turma_id: int) -> None:
    turma = sessao.get(Turma, turma_id)
    if turma is None:
        raise ValueError(f"Turma id={turma_id} não encontrada.")
    sessao.delete(turma)
    sessao.commit()


# ─── USUÁRIOS ────────────────────────────────────────────────────────────────

def listar_professores(sessao: Session) -> list[Usuario]:
    """Apenas professores ativos (para preencher selectbox de turmas)."""
    return list(
        sessao.scalars(
            select(Usuario)
            .where(Usuario.papel == "professor", Usuario.ativo == True)  # noqa: E712
            .order_by(Usuario.nome)
        )
    )


def listar_usuarios(sessao: Session, papel: str | None = None) -> list[Usuario]:
    """Todos os usuários do sistema, opcionalmente filtrados por papel."""
    stmt = select(Usuario).order_by(Usuario.papel, Usuario.nome)
    if papel:
        stmt = stmt.where(Usuario.papel == papel)
    return list(sessao.scalars(stmt))


def buscar_usuario(sessao: Session, usuario_id: int) -> Usuario | None:
    return sessao.get(Usuario, usuario_id)


def excluir_usuario(sessao: Session, usuario_id: int) -> None:
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise ValueError(f"Usuário id={usuario_id} não encontrado.")
    sessao.delete(usuario)
    sessao.commit()


def atualizar_avatar_usuario(
    sessao: Session, usuario_id: int, conteudo: bytes, extensao: str
) -> str:
    """Salva o arquivo de avatar em disco e grava o caminho no usuário. Retorna o caminho."""
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise ValueError(f"Usuário id={usuario_id} não encontrado.")

    AVATARS_DIR.mkdir(exist_ok=True)
    extensao = extensao.lower().lstrip(".")
    caminho = AVATARS_DIR / f"usuario_{usuario_id}.{extensao}"

    if usuario.foto and Path(usuario.foto) != caminho:
        Path(usuario.foto).unlink(missing_ok=True)

    caminho.write_bytes(conteudo)
    usuario.foto = str(caminho)
    sessao.commit()
    return usuario.foto


def remover_avatar_usuario(sessao: Session, usuario_id: int) -> None:
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise ValueError(f"Usuário id={usuario_id} não encontrado.")
    if usuario.foto:
        Path(usuario.foto).unlink(missing_ok=True)
        usuario.foto = None
        sessao.commit()


def atualizar_tema_usuario(sessao: Session, usuario_id: int, tema: str) -> None:
    if tema not in TEMAS_VALIDOS:
        raise ValueError(f"Tema '{tema}' inválido. Use: {TEMAS_VALIDOS}")
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise ValueError(f"Usuário id={usuario_id} não encontrado.")
    usuario.tema_preferido = tema
    sessao.commit()


# Mantido por compatibilidade — use criar_usuario_sistema (core/auth.py) para novos cadastros.
def criar_professor(
    sessao: Session,
    nome: str,
    login: str,
    cpf: str | None = None,
    email: str | None = None,
    telefone: str | None = None,
) -> Usuario:
    senha_hash = bcrypt.hashpw(b"trocar_no_primeiro_acesso", bcrypt.gensalt()).decode()
    prof = Usuario(
        nome=nome,
        login=login,
        cpf=cpf,
        email=email,
        telefone=telefone,
        senha_hash=senha_hash,
        papel="professor",
        ativo=True,
    )
    sessao.add(prof)
    sessao.commit()
    sessao.refresh(prof)
    return prof


def excluir_professor(sessao: Session, usuario_id: int) -> None:
    excluir_usuario(sessao, usuario_id)


# ─── EVENTOS ─────────────────────────────────────────────────────────────────

def criar_evento(
    sessao: Session,
    titulo: str,
    data: date,
    tipo: str = "outro",
    descricao: str | None = None,
    data_fim: date | None = None,
    criado_por_id: int | None = None,
) -> Evento:
    evento = Evento(
        titulo=titulo,
        data=data,
        data_fim=data_fim,
        tipo=tipo,
        descricao=descricao,
        criado_por_id=criado_por_id,
    )
    sessao.add(evento)
    sessao.commit()
    sessao.refresh(evento)
    return evento


def listar_eventos_ano(sessao: Session, ano: int) -> list[Evento]:
    from sqlalchemy import extract
    return list(
        sessao.scalars(
            select(Evento)
            .where(extract("year", Evento.data) == ano)
            .order_by(Evento.data, Evento.titulo)
        )
    )


def listar_eventos_mes(sessao: Session, ano: int, mes: int) -> list[Evento]:
    import calendar as _cal
    from datetime import date as _date
    from sqlalchemy import extract, or_, and_

    primeiro = _date(ano, mes, 1)
    ultimo = _date(ano, mes, _cal.monthrange(ano, mes)[1])

    return list(
        sessao.scalars(
            select(Evento)
            .where(
                or_(
                    # eventos de um dia dentro do mês
                    and_(
                        Evento.data_fim == None,  # noqa: E711
                        extract("year", Evento.data) == ano,
                        extract("month", Evento.data) == mes,
                    ),
                    # períodos que se sobrepõem com o mês
                    and_(
                        Evento.data_fim != None,  # noqa: E711
                        Evento.data <= ultimo,
                        Evento.data_fim >= primeiro,
                    ),
                )
            )
            .order_by(Evento.data, Evento.titulo)
        )
    )


def atualizar_evento(sessao: Session, evento_id: int, **campos) -> Evento:
    evento = sessao.get(Evento, evento_id)
    if evento is None:
        raise ValueError(f"Evento id={evento_id} não encontrado.")
    _campos_permitidos = {"titulo", "descricao", "data", "data_fim", "tipo"}
    for campo, valor in campos.items():
        if campo not in _campos_permitidos:
            raise ValueError(f"Campo '{campo}' não pode ser alterado.")
        setattr(evento, campo, valor)
    sessao.commit()
    sessao.refresh(evento)
    return evento


def excluir_evento(sessao: Session, evento_id: int) -> None:
    evento = sessao.get(Evento, evento_id)
    if evento is None:
        raise ValueError(f"Evento id={evento_id} não encontrado.")
    sessao.delete(evento)
    sessao.commit()


def importar_feriados_ano(
    sessao: Session,
    ano: int,
    criado_por_id: int | None = None,
) -> dict[str, int]:
    """
    Importa feriados nacionais (BrasilAPI), estaduais de Goiás e
    municipais de Catalão-GO.  Ignora duplicatas já gravadas no banco.
    Retorna {"importados": n, "ja_existiam": n}.
    """
    import requests as _req
    import holidays as _h

    # ── utilitário: Páscoa (Butcher) ─────────────────────────────────────────
    def _pascoa(y: int) -> date:
        a = y % 19; b = y // 100; c = y % 100
        d = b // 4; e = b % 4; f = (b + 8) // 25
        g = (b - f + 1) // 3; h = (19 * a + b - d - g + 15) % 30
        i = c // 4; k = c % 4; l = (32 + 2 * e + 2 * i - h - k) % 7
        m = (a + 11 * h + 22 * l) // 451
        mes = (h + l - 7 * m + 114) // 31
        dia = ((h + l - 7 * m + 114) % 31) + 1
        return date(y, mes, dia)

    from datetime import timedelta
    pascoa = _pascoa(ano)

    # Cada candidato: (data, titulo, descricao)
    candidatos: list[tuple[date, str, str]] = []
    datas_usadas: set[date] = set()

    def _add(d: date, titulo: str, desc: str) -> None:
        if d not in datas_usadas:
            datas_usadas.add(d)
            candidatos.append((d, titulo, desc))

    # ── 1. Feriados nacionais — BrasilAPI ────────────────────────────────────
    resp = _req.get(
        f"https://brasilapi.com.br/api/feriados/v1/{ano}",
        timeout=10,
    )
    resp.raise_for_status()
    for f in resp.json():
        y, m, d = map(int, f["date"].split("-"))
        _add(date(y, m, d), f["name"], "Feriado nacional")

    # ── 2. Feriados estaduais de Goiás (extras além dos nacionais) ───────────
    nac_go = _h.country_holidays("BR", subdiv="GO", years=ano)
    nacionais_lib = _h.country_holidays("BR", years=ano)
    for data_f, nome in sorted(nac_go.items()):
        if data_f not in nacionais_lib:
            _add(data_f, nome, "Feriado estadual — Goiás")

    # ── 3. Feriados municipais de Catalão-GO ─────────────────────────────────
    municipais_catalao = [
        # Carnaval (coberto pelos nacionais na maioria dos anos; _add ignora datas já usadas)
        (pascoa - timedelta(days=48), "Segunda-feira de Carnaval",    "Feriado municipal — Catalão/GO"),
        (pascoa - timedelta(days=47), "Terça-feira de Carnaval",      "Feriado municipal — Catalão/GO"),
        # Padroeira regional (Romaria de N.S. da Abadia - celebrada em Catalão)
        (date(ano,  8, 15), "Nossa Senhora da Abadia",                "Feriado municipal — Catalão/GO"),
        # Aniversário do município
        (date(ano, 10, 23), "Aniversário de Catalão-GO",              "Feriado municipal — Catalão/GO"),
        # Imaculada Conceição (feriado municipal em diversas cidades goianas)
        (date(ano, 12,  8), "Nossa Senhora da Conceição",             "Feriado municipal — Catalão/GO"),
    ]
    for data_f, nome, desc in municipais_catalao:
        _add(data_f, nome, desc)

    # ── Gravar no banco, ignorando duplicatas exatas (data + titulo + tipo) ──
    importados = ja_existiam = 0
    for data_f, titulo, descricao in candidatos:
        existe = sessao.scalars(
            select(Evento)
            .where(Evento.data == data_f)
            .where(Evento.titulo == titulo)
            .where(Evento.tipo == "feriado")
        ).first()
        if existe:
            ja_existiam += 1
        else:
            sessao.add(Evento(
                titulo=titulo,
                data=data_f,
                tipo="feriado",
                descricao=descricao,
                criado_por_id=criado_por_id,
            ))
            importados += 1

    sessao.commit()
    return {"importados": importados, "ja_existiam": ja_existiam}
