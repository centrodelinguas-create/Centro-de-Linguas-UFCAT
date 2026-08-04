"""
core/texto.py

Utilitários de texto para busca, usados pelos campos de busca das telas
(ex.: "Buscar aluno pelo nome"). Tornam a busca tolerante a acentuação.
"""

from __future__ import annotations

import unicodedata


def normaliza_busca(texto: str | None) -> str:
    """Remove acentos e diferenças de caixa, para comparação tolerante."""
    texto = (texto or "").strip().lower()
    sem_acentos = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sem_acentos if not unicodedata.combining(c))


def bate_busca(termo: str | None, *campos: str | None) -> bool:
    """Verifica se o termo buscado aparece em algum dos campos, ignorando acentos.

    Termo vazio bate com qualquer coisa (sem filtro aplicado).
    """
    termo_norm = normaliza_busca(termo)
    if not termo_norm:
        return True
    return any(termo_norm in normaliza_busca(campo) for campo in campos if campo)


def normaliza_cpf(texto: str | None) -> str:
    """Mantém só os dígitos, para comparar CPFs digitados com ou sem formatação."""
    return "".join(c for c in (texto or "") if c.isdigit())


def bate_busca_pessoa(termo: str | None, nome: str, cpf: str | None = None) -> bool:
    """Verifica se uma pessoa bate com o termo buscado: pelo nome (sem diferenciar
    acentos) ou pelo CPF (sem diferenciar formatação)."""
    termo = (termo or "").strip()
    if not termo:
        return True
    if bate_busca(termo, nome):
        return True
    termo_digits = normaliza_cpf(termo)
    return bool(termo_digits) and bool(cpf) and termo_digits in normaliza_cpf(cpf)
