"""Envía la plantilla de prueba `hello_world` para comprobar la conexión con Meta (T-07).

Uso (con el entorno de Docker levantado y el .env completo):

    docker compose exec backend python scripts/probar_meta.py +59171234567

El número debe estar registrado como destinatario del número de prueba en el
panel de Meta (WhatsApp → API Setup → To). Usa META_WHATSAPP_TOKEN,
META_WHATSAPP_PHONE_NUMBER_ID y META_API_VERSION del .env.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.nucleo.config import obtener_config  # noqa: E402

# Errores frecuentes de Meta con una explicación en español
EXPLICACIONES = {
    190: "El token venció o no es válido. Genera uno nuevo en WhatsApp → API Setup y actualiza META_WHATSAPP_TOKEN.",
    100: "Algún dato no es válido. Revisa META_WHATSAPP_PHONE_NUMBER_ID (es el ID del número, no el de la cuenta).",
    131030: "Ese número no está en la lista de destinatarios del número de prueba. Agrégalo en API Setup → To.",
    131026: "El destinatario no puede recibir el mensaje (¿tiene WhatsApp ese número?).",
}


def main(argumentos: list[str]) -> int:
    if len(argumentos) != 1 or not re.fullmatch(r"\+\d{8,15}", argumentos[0]):
        print("Uso: python scripts/probar_meta.py +59171234567  (formato internacional, sin espacios)")
        return 1
    destino = argumentos[0]
    config = obtener_config()
    if not config.meta_whatsapp_token or not config.meta_whatsapp_phone_number_id:
        print("Faltan META_WHATSAPP_TOKEN o META_WHATSAPP_PHONE_NUMBER_ID en el .env.")
        print("Después de editar el .env: docker compose up -d backend")
        return 1

    import httpx

    url = f"https://graph.facebook.com/{config.meta_api_version}/{config.meta_whatsapp_phone_number_id}/messages"
    cuerpo = {
        "messaging_product": "whatsapp",
        "to": destino.lstrip("+"),
        "type": "template",
        "template": {"name": "hello_world", "language": {"code": "en_US"}},
    }
    try:
        respuesta = httpx.post(
            url,
            json=cuerpo,
            headers={"Authorization": f"Bearer {config.meta_whatsapp_token.get_secret_value()}"},
            timeout=20,
        )
    except httpx.HTTPError as error:
        print(f"No se pudo conectar con Meta: {error}")
        return 1

    datos = respuesta.json() if respuesta.headers.get("content-type", "").startswith("application/json") else {}
    if respuesta.is_success:
        identificador = (datos.get("messages") or [{}])[0].get("id", "?")
        print(f"Mensaje enviado. Revisa WhatsApp en {destino}. (id de Meta: {identificador})")
        return 0
    error = datos.get("error", {})
    codigo = error.get("code")
    print(f"Meta rechazó el envío (HTTP {respuesta.status_code}, código {codigo}): {error.get('message', respuesta.text)}")
    if codigo in EXPLICACIONES:
        print(EXPLICACIONES[codigo])
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
