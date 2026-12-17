"""Por el túnel de Cloudflare solo pasan los webhooks.

El túnel rápido de desarrollo publica el backend entero en una URL de
internet. Cloudflare agrega el encabezado `CF-Ray` a todo lo que pasa por él:
si una solicitud lo trae y no va a `/webhooks/`, se responde 404. Así el inicio
de sesión, la documentación y los datos no quedan expuestos en internet.
"""

from __future__ import annotations

import json

from app.nucleo.solicitudes import ASGIApp, Receive, Scope, Send

PREFIJO_PERMITIDO = "/webhooks/"


def _viene_por_cloudflare(scope: Scope) -> bool:
    return any(nombre.lower() == b"cf-ray" for nombre, _ in scope.get("headers", []))


class MiddlewareTunel:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket") and _viene_por_cloudflare(scope):
            if not scope.get("path", "").startswith(PREFIJO_PERMITIDO):
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                    return
                cuerpo = json.dumps({"detail": "No encontrado."}).encode()
                await send(
                    {
                        "type": "http.response.start",
                        "status": 404,
                        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(cuerpo)).encode())],
                    }
                )
                await send({"type": "http.response.body", "body": cuerpo})
                return
        await self.app(scope, receive, send)
