"""
database/models.py

Modelos SQLAlchemy do Centro de Línguas — uma classe por tabela.
Estilo SQLAlchemy 2.0 (Mapped / mapped_column).

Os campos de status são String com valores combinados (ver comentários).
Eles poderiam virar Enum no futuro; String mantém tudo simples e flexível por ora.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.conexao import Base


class Usuario(Base):
    """Funcionário com acesso ao sistema: coordenadora, secretário ou professor."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    cpf: Mapped[str | None] = mapped_column(String(14), unique=True)
    nascimento: Mapped[date | None] = mapped_column(Date)
    email: Mapped[str | None] = mapped_column(String(120))
    telefone: Mapped[str | None] = mapped_column(String(20))
    login: Mapped[str] = mapped_column(String(50), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(255))  # hash bcrypt — nunca texto puro
    papel: Mapped[str] = mapped_column(String(20))  # coordenadora | secretario | professor
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    data_cadastro: Mapped[date] = mapped_column(Date, default=date.today)
    foto: Mapped[str | None] = mapped_column(String(255))  # caminho do arquivo de avatar
    tema_preferido: Mapped[str] = mapped_column(String(10), default="claro")  # claro | escuro

    # Um professor leciona várias turmas.
    turmas: Mapped[list["Turma"]] = relationship(back_populates="professor")


class Aluno(Base):
    """Aluno da escola. É apenas um registro — não acessa o sistema."""

    __tablename__ = "alunos"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Pessoa Beneficiada (o aluno em si)
    nome: Mapped[str] = mapped_column(String(120))
    nascimento: Mapped[date | None] = mapped_column(Date)

    # Contratante (quem assina o contrato — pode ser o próprio aluno se adulto,
    # ou o responsável legal se menor de idade)
    nome_contratante: Mapped[str | None] = mapped_column(String(120))
    rg_contratante: Mapped[str | None] = mapped_column(String(20))
    cpf_contratante: Mapped[str | None] = mapped_column(String(14))
    endereco_contratante: Mapped[str | None] = mapped_column(String(200))
    cidade_estado_contratante: Mapped[str | None] = mapped_column(String(100))
    telefone_contratante: Mapped[str | None] = mapped_column(String(20))
    email_contratante: Mapped[str | None] = mapped_column(String(120))

    # Material didático
    situacao_material: Mapped[str | None] = mapped_column(String(50))

    # Controle
    data_matricula: Mapped[date] = mapped_column(Date, default=date.today)
    status: Mapped[str] = mapped_column(
        String(20), default="ativo"
    )  # ativo | trancado | concluido | desistente

    # Um aluno pode ter várias matrículas (em turmas diferentes / ao longo do tempo).
    matriculas: Mapped[list["Matricula"]] = relationship(back_populates="aluno")


class Curso(Base):
    """O que a escola oferece (idioma + nível). Independe de horário ou professor."""

    __tablename__ = "cursos"

    id: Mapped[int] = mapped_column(primary_key=True)
    idioma: Mapped[str] = mapped_column(String(50))  # ex.: Inglês, Espanhol
    nivel: Mapped[str] = mapped_column(String(30))  # ex.: A1, A2, B1
    carga_horaria: Mapped[int | None] = mapped_column(Integer)  # em horas
    mensalidade: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)

    # Um curso pode dar origem a várias turmas ao longo do tempo.
    turmas: Mapped[list["Turma"]] = relationship(back_populates="curso")


class Turma(Base):
    """Oferta concreta de um curso: junta curso + professor + horário."""

    __tablename__ = "turmas"

    id: Mapped[int] = mapped_column(primary_key=True)
    curso_id: Mapped[int] = mapped_column(ForeignKey("cursos.id"))
    professor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    dias_horario: Mapped[str | None] = mapped_column(String(60))  # ex.: "Seg/Qua 19h"
    sala: Mapped[str | None] = mapped_column(String(30))
    inicio: Mapped[date | None] = mapped_column(Date)
    fim: Mapped[date | None] = mapped_column(Date)
    vagas: Mapped[int | None] = mapped_column(Integer)

    curso: Mapped["Curso"] = relationship(back_populates="turmas")
    professor: Mapped["Usuario"] = relationship(back_populates="turmas")
    matriculas: Mapped[list["Matricula"]] = relationship(back_populates="turma")
    frequencias_professor: Mapped[list["FrequenciaProfessor"]] = relationship(
        back_populates="turma"
    )


class Matricula(Base):
    """Liga um aluno a uma turma. É o centro do sistema."""

    __tablename__ = "matriculas"

    id: Mapped[int] = mapped_column(primary_key=True)
    aluno_id: Mapped[int] = mapped_column(ForeignKey("alunos.id"))
    turma_id: Mapped[int] = mapped_column(ForeignKey("turmas.id"))
    data: Mapped[date] = mapped_column(Date, default=date.today)
    status: Mapped[str] = mapped_column(
        String(20), default="ativa"
    )  # ativa | cancelada | concluida
    valor_acordado: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2)
    )  # pode diferir da mensalidade (descontos/bolsas)

    aluno: Mapped["Aluno"] = relationship(back_populates="matriculas")
    turma: Mapped["Turma"] = relationship(back_populates="matriculas")
    pagamentos: Mapped[list["Pagamento"]] = relationship(back_populates="matricula")
    frequencias: Mapped[list["FrequenciaAluno"]] = relationship(
        back_populates="matricula"
    )


class Pagamento(Base):
    """Pagamento de uma matrícula (mensalidade)."""

    __tablename__ = "pagamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    matricula_id: Mapped[int] = mapped_column(ForeignKey("matriculas.id"))
    referencia: Mapped[str | None] = mapped_column(String(20))  # mês/competência
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    vencimento: Mapped[date | None] = mapped_column(Date)
    data_pagamento: Mapped[date | None] = mapped_column(Date)  # nulo enquanto não pago
    forma_pagamento: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(
        String(20), default="pendente"
    )  # pago | pendente | atrasado

    matricula: Mapped["Matricula"] = relationship(back_populates="pagamentos")


class FrequenciaAluno(Base):
    """Presença de um aluno (via matrícula) numa aula específica."""

    __tablename__ = "frequencias_aluno"

    id: Mapped[int] = mapped_column(primary_key=True)
    matricula_id: Mapped[int] = mapped_column(ForeignKey("matriculas.id"))
    data_aula: Mapped[date] = mapped_column(Date)
    situacao: Mapped[str] = mapped_column(
        String(20)
    )  # presente | ausente | justificado

    matricula: Mapped["Matricula"] = relationship(back_populates="frequencias")


class FrequenciaProfessor(Base):
    """Registro da aula de uma turma (a turma já define o professor)."""

    __tablename__ = "frequencias_professor"

    id: Mapped[int] = mapped_column(primary_key=True)
    turma_id: Mapped[int] = mapped_column(ForeignKey("turmas.id"))
    data_aula: Mapped[date] = mapped_column(Date)
    situacao: Mapped[str] = mapped_column(String(20))  # dada | cancelada

    turma: Mapped["Turma"] = relationship(back_populates="frequencias_professor")


class Evento(Base):
    """Evento/atividade/período/notícia no calendário."""

    __tablename__ = "eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str | None] = mapped_column(String(500))
    data: Mapped[date] = mapped_column(Date)
    data_fim: Mapped[date | None] = mapped_column(Date)  # para períodos com intervalo de datas
    tipo: Mapped[str] = mapped_column(
        String(30), default="outro"
    )  # atividade | periodo_matricula | periodo_letivo | evento | noticia | reuniao | feriado | aula_especial | outro
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)

    criado_por: Mapped["Usuario | None"] = relationship()
