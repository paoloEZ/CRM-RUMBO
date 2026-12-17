"""Webhook de Meta (WhatsApp, y luego Messenger e Instagram).

- `GET /webhooks/meta`: Meta lo llama una vez al configurar la URL. Si el
  token coincide con META_VERIFY_TOKEN, se devuelve el `hub.challenge`.
- `POST /webhooks/meta`: cada notificación. Se verifica la firma; si no es
  válida, 401. Por ahora (T-07) se registra un resumen sin datos personales;
  T-12 guarda contactos, conversaciones y mensajes.

Meta reintenta si no recibe 200 a tiempo, así que la respuesta es inmediata.
"""

from __future__ import annotations

import hmac
import json
import logging

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import PlainTextResponse

from app.canales.meta.firma import firma_valida, resumen
from app.nucleo.config import obtener_config

router = APIRouter(prefix="/webhooks/meta", tags=["webhooks"])
registro = logging.getLogger("rumbo.webhook.meta")


@router.get("", response_class=PlainTextResponse, summary="Verificación del webhook por Meta")
def verificar(solicitud: Request) -> str:
    parametros = solicitud.query_params
    esperado = obtener_config().meta_verify_token
    token = parametros.get("hub.verify_token", "")
    if (
        parametros.get("hub.mode") != "subscribe"
        or esperado is None
        or not hmac.compare_digest(token.encode(), esperado.get_secret_value().encode())
    ):
        registro.warning("verificación del webhook rechazada")
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Token de verificación incorrecto.")
    registro.info("webhook de Meta verificado")
    return parametros.get("hub.challenge", "")


@router.post("", summary="Notificaciones de Meta")
async def recibir(solicitud: Request) -> dict[str, bool]:
    secreto = obtener_config().meta_app_secret
    if secreto is None:
        registro.error("llegó un webhook pero falta META_APP_SECRET en el .env")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Webhook sin configurar.")
    cuerpo = await solicitud.body()
    if not firma_valida(cuerpo, solicitud.headers.get("x-hub-signature-256"), secreto.get_secret_value()):
        registro.warning("webhook con firma inválida")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Firma inválida.")
    try:
        evento = json.loads(cuerpo)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cuerpo inválido.") from None
    registro.info("webhook de Meta recibido", extra={"datos": resumen(evento)})
    return {"recibido": True}
