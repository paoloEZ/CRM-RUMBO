"""Token de sesión firmado (HMAC-SHA256), guardado en una cookie HttpOnly.

Formato: `<datos>.<firma>`, ambos en base64url. Los datos llevan el id del
usuario, su rol, cuándo se emitió y cuándo vence. No lleva datos personales.
Si alguien cambia un solo carácter, la firma deja de coincidir y el token no
vale. Cambiar SECRETO_SESION invalida todas las sesiones abiertas.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class DatosSesion:
    usuario_id: int
    rol: str
    emitido: datetime
    vence: datetime


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def _desde_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def _firma(cuerpo: str, secreto: str) -> str:
    return _b64(hmac.new(secreto.encode(), cuerpo.encode("ascii"), hashlib.sha256).digest())


def crear_token(usuario_id: int, rol: str, ahora: datetime, duracion: timedelta, secreto: str) -> str:
    datos = {"u": usuario_id, "r": rol, "e": int(ahora.timestamp()), "v": int((ahora + duracion).timestamp())}
    cuerpo = _b64(json.dumps(datos, separators=(",", ":")).encode())
    return f"{cuerpo}.{_firma(cuerpo, secreto)}"


def leer_token(token: str | None, secreto: str, ahora: datetime) -> DatosSesion | None:
    """Devuelve los datos si el token es auténtico y no venció; si no, None."""
    if not token or token.count(".") != 1:
        return None
    cuerpo, firma = token.split(".")
    if not hmac.compare_digest(firma, _firma(cuerpo, secreto)):
        return None
    try:
        datos = json.loads(_desde_b64(cuerpo))
        vence = datetime.fromtimestamp(datos["v"], ahora.tzinfo)
        emitido = datetime.fromtimestamp(datos["e"], ahora.tzinfo)
        sesion = DatosSesion(usuario_id=int(datos["u"]), rol=str(datos["r"]), emitido=emitido, vence=vence)
    except (ValueError, KeyError, TypeError):
        return None
    return sesion if ahora < sesion.vence else None
