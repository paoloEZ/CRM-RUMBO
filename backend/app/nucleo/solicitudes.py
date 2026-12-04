"""Middleware ASGI que identifica y registra cada solicitud HTTP.

- Usa el encabezado `X-Request-ID` si viene (y es razonable) o genera uno.
- Lo deja disponible para los registros mientras dura la solicitud y lo
  devuelve en la respuesta.
- Al terminar registra método, ruta, estado y duración. La ruta va sin la
  query: el webhook de Meta trae su token de verificación ahí.

Es ASGI puro (no depende de FastAPI) para poder probarlo sin servidor.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from app.nucleo.logs import id_solicitud_actual

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

ENCABEZADO = b"x-request-id"
_ID_VALIDO = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_RUTAS_SILENCIOSAS = {"/salud"}  # el chequeo de Docker corre cada 10 s: solo se registra si falla

registro = logging.getLogger("rumbo.solicitudes")


def _id_entrante(scope: Scope) -> str | None:
    for nombre, valor in scope.get("headers", []):
        if nombre.lower() == ENCABEZADO:
            texto = valor.decode("latin-1")
            return texto if _ID_VALIDO.match(texto) else None
    return None


class MiddlewareSolicitudes:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        id_solicitud = _id_entrante(scope) or uuid.uuid4().hex[:16]
        marca = id_solicitud_actual.set(id_solicitud)
        inicio = time.perf_counter()
        estado = 500
        respuesta_iniciada = False

        async def enviar(mensaje: Message) -> None:
            nonlocal estado, respuesta_iniciada
            if mensaje["type"] == "http.response.start":
                respuesta_iniciada = True
                estado = mensaje["status"]
                encabezados = list(mensaje.get("headers", []))
                encabezados.append((ENCABEZADO, id_solicitud.encode("latin-1")))
                mensaje["headers"] = encabezados
            await send(mensaje)

        try:
            await self.app(scope, receive, enviar)
        except Exception:
            # Starlette vuelve a lanzar el error después de enviar la respuesta 500.
            # Si la respuesta ya salió, el error ya quedó registrado: no se repite.
            if not respuesta_iniciada:
                raise
        finally:
            ruta = scope.get("path", "")
            if not (ruta in _RUTAS_SILENCIOSAS and estado < 400):
                nivel = logging.ERROR if estado >= 500 else logging.WARNING if estado >= 400 else logging.INFO
                registro.log(
                    nivel,
                    "solicitud",
                    extra={
                        "datos": {
                            "metodo": scope.get("method"),
                            "ruta": ruta,
                            "estado": estado,
                            "duracion_ms": round((time.perf_counter() - inicio) * 1000, 1),
                        }
                    },
                )
            id_solicitud_actual.reset(marca)
