"""Busca de clientes tolerante: sem acento, palavras em qualquer ordem, CPF ou telefone.

A comparação é feita em Python, e não no banco, para dar o mesmo resultado no SQLite
(desenvolvimento) e no PostgreSQL (produção) sem depender da extensão ``unaccent``.
"""

import unicodedata

from .models import Cliente, so_digitos

MINIMO_DIGITOS_CPF = 3
MINIMO_DIGITOS_TELEFONE = 4  # com 3 dígitos quase todo telefone apareceria


def sem_acento(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in decomposto if not unicodedata.combining(c)).casefold()


def ids_por_nome(q: str) -> list[int]:
    """Clientes cujo nome contém todas as palavras digitadas."""
    palavras = sem_acento(q).split()
    if not palavras:
        return []
    return [
        pk for pk, nome in Cliente.objects.values_list("pk", "nome")
        if all(palavra in sem_acento(nome) for palavra in palavras)
    ]


def ids_por_numero(q: str) -> list[int]:
    """Clientes pelo CPF ou telefone, com ou sem pontuação. Texto com letras não é número."""
    digitos = so_digitos(q)
    if len(digitos) < MINIMO_DIGITOS_CPF or any(c.isalpha() for c in q):
        return []
    return [
        pk for pk, cpf, telefone in Cliente.objects.values_list("pk", "cpf", "telefone_whatsapp")
        if digitos in cpf
        or (len(digitos) >= MINIMO_DIGITOS_TELEFONE and digitos in so_digitos(str(telefone or "")))
    ]
