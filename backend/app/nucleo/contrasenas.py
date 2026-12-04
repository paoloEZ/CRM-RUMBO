"""Contraseñas con Argon2id (RNF-05)."""

from __future__ import annotations

from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()  # Argon2id con los parámetros recomendados por la librería

LARGO_MINIMO = 10


def hashear(contrasena: str) -> str:
    if len(contrasena) < LARGO_MINIMO:
        raise ValueError(f"la contraseña debe tener al menos {LARGO_MINIMO} caracteres")
    return _hasher.hash(contrasena)


def verificar(hash_guardado: str, contrasena: str) -> tuple[bool, bool]:
    """Devuelve (es_correcta, conviene_rehashear)."""
    try:
        _hasher.verify(hash_guardado, contrasena)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, False
    return True, _hasher.check_needs_rehash(hash_guardado)


@lru_cache
def _hash_ficticio() -> str:
    return _hasher.hash("contrasena-que-nadie-usa")


def gastar_tiempo_igual(contrasena: str) -> None:
    """Si el correo no existe, se verifica igual contra un hash ficticio, para que
    la respuesta tarde lo mismo y no revele qué correos están registrados."""
    verificar(_hash_ficticio(), contrasena)
