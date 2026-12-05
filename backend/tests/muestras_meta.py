"""Notificaciones de ejemplo con la forma que envía Meta (WhatsApp Cloud API v25).

Todos los datos son ficticios: números 5917000xxxx, BSUID inventados, nombres de
prueba. Sirven para probar la recepción sin depender de Meta.
"""

from __future__ import annotations

LINEA = "100000000000001"  # phone_number_id de la línea de prueba
WABA = "200000000000001"


def _envolver(campo: str, valor: dict) -> dict:
    valor = {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "59170000000", "phone_number_id": LINEA},
        **valor,
    }
    return {
        "object": "whatsapp_business_account",
        "entry": [{"id": WABA, "changes": [{"field": campo, "value": valor}]}],
    }


def mensaje(
    wamid: str,
    texto: str = "Hola, quiero información",
    *,
    bsuid: str = "BO.PRUEBA0000000001",
    telefono: str | None = "59170000001",
    nombre: str = "Prueba Ficticia",
    username: str | None = None,
    momento: int = 1765000000,
    tipo: str = "text",
    contenido: dict | None = None,
    referral: dict | None = None,
) -> dict:
    perfil = {"name": nombre} | ({"username": username} if username else {})
    contacto = {"profile": perfil, "user_id": bsuid} | ({"wa_id": telefono} if telefono else {})
    m: dict = {"from_user_id": bsuid, "id": wamid, "timestamp": str(momento), "type": tipo}
    if telefono:
        m["from"] = telefono
    m[tipo] = contenido if contenido is not None else {"body": texto}
    if referral:
        m["referral"] = referral
    return _envolver("messages", {"contacts": [contacto], "messages": [m]})


def eco(
    wamid: str,
    texto: str = "Hola, te escribimos de la universidad",
    *,
    bsuid: str = "BO.PRUEBA0000000001",
    telefono: str | None = "59170000001",
    momento: int = 1765000100,
    tipo: str = "text",
    contenido: dict | None = None,
) -> dict:
    e: dict = {"from": "59170000000", "to_user_id": bsuid, "id": wamid, "timestamp": str(momento), "type": tipo}
    if telefono:
        e["to"] = telefono
    e[tipo] = contenido if contenido is not None else {"body": texto}
    contacto = {"user_id": bsuid} | ({"wa_id": telefono} if telefono else {})
    return _envolver("smb_message_echoes", {"contacts": [contacto], "message_echoes": [e]})


def estado(wamid: str) -> dict:
    return _envolver(
        "messages",
        {
            "statuses": [
                {
                    "id": wamid,
                    "status": "delivered",
                    "timestamp": "1765000200",
                    "recipient_id": "59170000001",
                    "recipient_user_id": "BO.PRUEBA0000000001",
                }
            ]
        },
    )


def historial() -> dict:
    return _envolver(
        "history",
        {
            "history": [
                {
                    "metadata": {"phase": 0, "chunk_order": 1, "progress": 100},
                    "threads": [
                        {
                            "id": "59170000009",
                            "messages": [
                                {
                                    "from": "59170000009",
                                    "id": "wamid.H1",
                                    "timestamp": "1760000000",
                                    "type": "text",
                                    "text": {"body": "mensaje viejo"},
                                }
                            ],
                        }
                    ],
                }
            ]
        },
    )
