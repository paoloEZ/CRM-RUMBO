"""Normalización de textos para comparar nombres y valores de catálogo (RN-43).

La usan los alias de catálogo, el importador y el cruce con inscritos: dos
textos que solo difieren en mayúsculas, tildes, signos o emojis quedan iguales.
Viene del código de referencia de docs/06-datos-de-origen/normalizacion.py.
"""

from __future__ import annotations

import re
import unicodedata

_SIGNOS = re.compile(r"[^a-z0-9 ]+")
_ESPACIOS = re.compile(r"\s+")


def normalizar_texto(texto: object) -> str:
    """Minúsculas, sin tildes (la ñ queda como n), sin emojis ni signos, espacios simples."""
    if texto is None:
        return ""
    descompuesto = unicodedata.normalize("NFKD", str(texto))
    sin_tildes = "".join(c for c in descompuesto if not unicodedata.combining(c)).lower()
    return _ESPACIOS.sub(" ", _SIGNOS.sub(" ", sin_tildes)).strip()
