"""Cliente de WhatsApp Cloud API para mensajes libres (T-13)."""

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
