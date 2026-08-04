"""
criar_banco.py

Cria no PostgreSQL todas as tabelas definidas pelos modelos.
Rode UMA VEZ, a partir da raiz do projeto, com o PostgreSQL já no ar:

    python criar_banco.py

Pré-requisito: o banco indicado em DB_NAME já deve existir no PostgreSQL.
Crie-o antes (ex.: no psql ou pgAdmin):

    CREATE DATABASE centro_de_linguas;
"""

from sqlalchemy import text

from database.conexao import Base, engine

# Importar os modelos registra todas as tabelas na Base.
from database import models  # noqa: F401


def _aplicar_migracoes() -> None:
    """Aplica alterações incrementais em tabelas já existentes."""
    with engine.connect() as conn:
        conn.execute(text(
            "ALTER TABLE eventos ADD COLUMN IF NOT EXISTS data_fim DATE"
        ))
        conn.execute(text(
            "ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS foto VARCHAR(255)"
        ))
        conn.execute(text(
            "ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS tema_preferido VARCHAR(10) DEFAULT 'claro'"
        ))
        conn.commit()
    print("Migrações aplicadas.")


if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("Tabelas criadas/verificadas no PostgreSQL.")
    _aplicar_migracoes()
