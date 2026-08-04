"""
database/conexao.py

Configuração da conexão com o PostgreSQL via SQLAlchemy.

As credenciais NÃO ficam no código: são lidas de variáveis de ambiente
(ou de um arquivo .env na raiz do projeto). Copie .env.example para .env
e preencha com os dados do seu PostgreSQL antes de rodar.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# python-dotenv é opcional. Se estiver instalado, carrega o arquivo .env
# automaticamente. Se não estiver, as variáveis precisam vir do ambiente.
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def _carregar_secrets_do_streamlit() -> None:
    """No Streamlit Community Cloud as credenciais ficam em st.secrets
    (configuradas pelo navegador, não em um arquivo .env). Copia para
    os.environ se ainda não estiverem definidas, para que o resto do
    código continue lendo só variáveis de ambiente.

    Fora do Streamlit (ex.: criar_banco.py rodado no terminal) o import
    de streamlit funciona normalmente mas st.secrets fica vazio se não
    houver secrets.toml — por isso o try/except cobre os dois casos.
    """
    try:
        import streamlit as st

        for chave in ("DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_NAME", "DB_SSLMODE"):
            if chave not in os.environ and chave in st.secrets:
                os.environ[chave] = str(st.secrets[chave])
    except Exception:
        pass


def _montar_url() -> str:
    """Monta a URL de conexão do PostgreSQL a partir das variáveis de ambiente.

    Para um único computador, DB_HOST = localhost.
    Para vários computadores acessando uma máquina central, DB_HOST = IP dessa máquina.
    Para um banco na nuvem (ex.: Neon, Supabase), DB_HOST = host fornecido pelo provedor
    e normalmente é preciso DB_SSLMODE=require.
    """
    _carregar_secrets_do_streamlit()

    usuario = os.environ.get("DB_USER", "postgres")
    senha = os.environ.get("DB_PASSWORD", "")
    host = os.environ.get("DB_HOST", "localhost")
    porta = os.environ.get("DB_PORT", "5432")
    nome = os.environ.get("DB_NAME", "centro_de_linguas")
    sslmode = os.environ.get("DB_SSLMODE")
    # 'postgresql+psycopg' usa o driver psycopg (versão 3).
    url = f"postgresql+psycopg://{usuario}:{senha}@{host}:{porta}/{nome}"
    if sslmode:
        url += f"?sslmode={sslmode}"
    return url


# O engine é o ponto central de comunicação com o banco.
# echo: imprime no console o SQL gerado — útil para aprender/depurar, mas cada
# instrução impressa custa tempo, então fica desligado por padrão. Para ligar
# temporariamente: defina DB_ECHO=1 no ambiente (ou no .env).
# pool_pre_ping evita erros/latência de conexões que ficaram ociosas por muito
# tempo e foram derrubadas pelo servidor.
_echo = os.environ.get("DB_ECHO", "0").strip().lower() in ("1", "true", "yes")
engine = create_engine(_montar_url(), echo=_echo, pool_pre_ping=True)

# Fábrica de sessões. Use sempre dentro de um 'with' para garantir o fechamento:
#     with Session() as sessao:
#         sessao.add(aluno)
#         sessao.commit()
Session = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Classe-base de todos os modelos. Toda tabela herda desta classe."""

    pass
