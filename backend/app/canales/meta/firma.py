"""Verificación de la firma de los webhooks de Meta (RNF-05).

Meta firma cada notificación con HMAC-SHA256 del cuerpo exacto, usando el
secreto de la app, y la manda en el encabezado `X-Hub-Signature-256` como
`sha256=<hex>`. Si la firma no coincide, la notificación no viene de Meta.
"""

from __future__ import annotations

import hashlib
import hmac

PREFIJO = "sha256="


def firma_esperada(cuerpo: bytes, secreto: str) -> str:
    return PREFIJO + hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()


def firma_valida(cuerpo: bytes, encabezado: str | None, secreto: str) -> bool:
    if not encabezado or not encabezado.startswith(PREFIJO) or not secreto:
        return False
    return hmac.compare_digest(encabezado.strip().lower(), firma_esperada(cuerpo, secreto))


def resumen(evento: dict) -> dict[str, object]:
    """Qué trajo la notificación, sin datos personales: solo tipos y cantidades."""
    campos: list[str] = []
    mensajes = estados = 0
    for entrada in evento.get("entry", []) or []:
        for cambio in entrada.get("changes", []) or []:
            campos.append(str(cambio.get("field")))
            valor = cambio.get("value") or {}
            mensajes += len(valor.get("messages", []) or [])
            estados += len(valor.get("statuses", []) or [])
    return {"objeto": evento.get("object"), "campos": sorted(set(campos)), "mensajes": mensajes, "estados": estados}
