"""
criar_admin.py

Script de setup inicial: cria a primeira conta de coordenadora.

Uso:
    python criar_admin.py                          # padrão: login=admin, senha=admin123
    python criar_admin.py "Maria Silva" admin s3cr3t0

Execute UMA vez antes de abrir o sistema pela primeira vez.
Se o login já existir, o script sai sem fazer nada.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from sqlalchemy import select

from core.auth import criar_usuario_sistema
from database.conexao import Session
from database.models import Usuario


def main() -> None:
    args = sys.argv[1:]
    nome = args[0] if len(args) > 0 else "Coordenadora"
    login = args[1] if len(args) > 1 else "admin"
    senha = args[2] if len(args) > 2 else "admin123"

    with Session() as s:
        existente = s.scalar(select(Usuario).where(Usuario.login == login))
        if existente:
            print(f"Usuário com login '{login}' já existe. Nenhuma alteração feita.")
            return

        criar_usuario_sistema(s, nome=nome, login=login, senha=senha, papel="coordenadora")

    print("Coordenadora criada com sucesso!")
    print(f"  Nome:  {nome}")
    print(f"  Login: {login}")
    print(f"  Senha: {senha}")
    print("\nAlter a senha pelo sistema após o primeiro acesso.")


if __name__ == "__main__":
    main()
