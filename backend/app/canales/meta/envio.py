"""Cliente de WhatsApp Cloud API para mensajes libres (T-13)."""

import re

import httpx

from app.nucleo.config import Config


class ErrorEnvio(Exception):
    """Error de Meta apto para mostrar al operador, sin datos del destinatario."""

    def __init__(self, detalle: str, *, incierto: bool = False):
        super().__init__(detalle)
        self.incierto = incierto


def detalle_error(codigo: object) -> str:
    if codigo == 131030:
        return "Meta rechazó al destinatario según la lista de la línea de prueba (código 131030)."
    if type(codigo) is int:
        return f"Meta reportó un fallo de entrega (código {codigo})."
    return "Meta reportó un fallo de entrega."


def enviar(config: Config, linea: str, destinatario: dict[str, str], contenido: dict) -> str:
    assert config.meta_whatsapp_token is not None
    try:
        respuesta = httpx.post(
            f"https://graph.facebook.com/{config.meta_api_version}/{linea}/messages",
            headers={"Authorization": f"Bearer {config.meta_whatsapp_token.get_secret_value()}"},
            json={"messaging_product": "whatsapp", "recipient_type": "individual", **destinatario, **contenido},
            timeout=httpx.Timeout(10, connect=3),
        )
    except httpx.HTTPError:
        raise ErrorEnvio("Meta no confirmó el envío. Verifica el chat antes de reenviar.", incierto=True) from None

    try:
        datos = respuesta.json()
    except ValueError:
        datos = {}
    if not isinstance(datos, dict):
        datos = {}

    if respuesta.is_server_error:
        raise ErrorEnvio("Meta no confirmó el envío. Verifica el chat antes de reenviar.", incierto=True)
    if not respuesta.is_success:
        error = datos.get("error")
        codigo = error.get("code") if isinstance(error, dict) else None
        raise ErrorEnvio(detalle_error(codigo))

    mensajes = datos.get("messages")
    if isinstance(mensajes, list) and mensajes and isinstance(mensajes[0], dict):
        externo_id = mensajes[0].get("id")
        if isinstance(externo_id, str) and externo_id.startswith("wamid.") and len(externo_id) > len("wamid."):
            return externo_id
    raise ErrorEnvio("Meta aceptó la solicitud sin confirmar el identificador del mensaje.", incierto=True)


def cargar_imagen(config: Config, linea: str, imagen: bytes, mime: str) -> str:
    """Sube el adjunto con las credenciales de la misma línea que lo va a enviar."""
    assert config.meta_whatsapp_token is not None
    extension = "png" if mime == "image/png" else "jpg"
    try:
        respuesta = httpx.post(
            f"https://graph.facebook.com/{config.meta_api_version}/{linea}/media",
            headers={"Authorization": f"Bearer {config.meta_whatsapp_token.get_secret_value()}"},
            data={"messaging_product": "whatsapp"},
            files={"file": (f"adjunto.{extension}", imagen, mime)},
            timeout=httpx.Timeout(20, connect=3),
        )
        datos = respuesta.json() if respuesta.is_success else None
    except (httpx.HTTPError, ValueError):
        datos = None
    media_id = datos.get("id") if isinstance(datos, dict) else None
    if isinstance(media_id, str) and re.fullmatch(r"[0-9]{1,40}", media_id):
        return media_id
    raise ErrorEnvio("WhatsApp no pudo cargar la imagen. Puedes volver a intentarlo.")
