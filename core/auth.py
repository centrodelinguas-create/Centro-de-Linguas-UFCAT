"""
core/auth.py

Autenticação, hash de senhas e verificação de permissões.
A verificação de permissão fica AQUI — nunca espalhada pela UI.
"""

from __future__ import annotations

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import Usuario

PAPEIS_VALIDOS = {"coordenadora", "secretario", "professor"}

# Mapa de ações permitidas por papel.
# A UI usa `pode(papel, acao)` para habilitar/desabilitar elementos.
_PERMISSOES: dict[str, frozenset[str]] = {
    "coordenadora": frozenset({
        "gerenciar_funcionarios",
        "gerenciar_alunos",
        "gerenciar_turmas",
        "matricular",
        "pagamentos",
        "frequencia_alunos_editar",
        "frequencia_professor_editar",
        "relatorios",
    }),
    "secretario": frozenset({
        "gerenciar_alunos",
        "gerenciar_turmas",
        "matricular",
        "pagamentos",
        "frequencia_alunos_ver",
        "frequencia_professor_editar",
        "relatorios_parcial",
    }),
    "professor": frozenset({
        "frequencia_alunos_propria_editar",
        "frequencia_professor_propria_ver",
        "relatorios_proprias_turmas",
    }),
}


def hash_senha(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def verificar_login(sessao: Session, login: str, senha: str) -> Usuario | None:
    """Retorna o usuário ativo se as credenciais baterem; None caso contrário."""
    usuario = sessao.scalar(
        select(Usuario).where(Usuario.login == login, Usuario.ativo == True)  # noqa: E712
    )
    if usuario is None:
        return None
    if bcrypt.checkpw(senha.encode(), usuario.senha_hash.encode()):
        return usuario
    return None


def verificar_senha_usuario(sessao: Session, usuario_id: int, senha: str) -> bool:
    """Confirma a senha do usuário logado — usado para reautenticar antes de
    ações sensíveis (ex.: excluir um registro), sem exigir login/logout."""
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        return False
    return bcrypt.checkpw(senha.encode(), usuario.senha_hash.encode())


def pode(papel: str, acao: str) -> bool:
    """Verifica se um papel tem permissão para realizar a ação indicada."""
    return acao in _PERMISSOES.get(papel, frozenset())


def criar_usuario_sistema(
    sessao: Session,
    nome: str,
    login: str,
    senha: str,
    papel: str,
    cpf: str | None = None,
    nascimento=None,
    email: str | None = None,
    telefone: str | None = None,
) -> Usuario:
    if papel not in PAPEIS_VALIDOS:
        raise ValueError(f"Papel '{papel}' inválido. Use: {PAPEIS_VALIDOS}")
    usuario = Usuario(
        nome=nome,
        login=login,
        senha_hash=hash_senha(senha),
        papel=papel,
        cpf=cpf,
        nascimento=nascimento,
        email=email,
        telefone=telefone,
        ativo=True,
    )
    sessao.add(usuario)
    sessao.commit()
    sessao.refresh(usuario)
    return usuario


def redefinir_senha(sessao: Session, usuario_id: int, nova_senha: str) -> None:
    usuario = sessao.get(Usuario, usuario_id)
    if usuario is None:
        raise ValueError(f"Usuário id={usuario_id} não encontrado.")
    usuario.senha_hash = hash_senha(nova_senha)
    sessao.commit()
