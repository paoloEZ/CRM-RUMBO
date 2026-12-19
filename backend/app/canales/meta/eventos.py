"""Lectura de las notificaciones de WhatsApp que manda Meta (T-12).

Convierte el JSON del webhook en objetos simples, sin tocar la base:

- `Entrante`: mensaje de una persona a una de nuestras líneas (campo `messages`).
- `EcoApp`: copia de un mensaje que alguien envió desde la app WhatsApp Business
  o un dispositivo vinculado (campo `smb_message_echoes`, coexistencia, RN-19).

Los estados de entrega del campo `messages` se leen para T-13.
El historial que Meta sincroniza al conectar un número (`history`)
y los contactos de la app (`smb_app_state_sync`) no se importan (RN-47).

La identidad de la persona es su BSUID (`user_id`), que llega en todos los
mensajes; el teléfono (`wa_id`) llega solo si la persona no lo ocultó (RN-31).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

# Tipo de Meta → tipo de mensaje del CRM (columna mensaje.tipo)
TIPOS = {
    "text": "texto",
    "image": "imagen",
    "audio": "audio",
    "voice": "audio",
    "video": "video",
    "document": "documento",
    "sticker": "sticker",
    "location": "ubicacion",
    "contacts": "contactos",
    "interactive": "interactivo",
    "button": "interactivo",
    "reaction": "reaccion",
    "template": "plantilla",
}


@dataclass(frozen=True)
class Entrante:
    linea_externo_id: str  # phone_number_id de la línea que recibió
    persona_id: str  # BSUID; si no llegó, el wa_id
    telefono: str | None  # wa_id tal como lo manda Meta (solo dígitos), si está disponible
    nombre_perfil: str | None
    username: str | None
    externo_id: str  # wamid
    momento: datetime
    tipo: str
    texto: str | None
    anuncio_id: str | None  # si llegó desde un anuncio de Meta (RN-23)
    payload: dict = field(repr=False)


@dataclass(frozen=True)
class EcoApp:
    linea_externo_id: str
    persona_id: str
    telefono: str | None
    externo_id: str
    momento: datetime
    tipo: str
    texto: str | None
    payload: dict = field(repr=False)


ESTADOS_ENTREGA = {
    "sent": "enviado",
    "delivered": "entregado",
    "read": "leido",
    "failed": "fallido",
}


@dataclass(frozen=True)
class EstadoEntrega:
    linea_externo_id: str
    externo_id: str
    estado: str
    momento: datetime
    codigo_error: int | None = None


@dataclass
class Lectura:
    entrantes: list[Entrante] = field(default_factory=list)
    ecos: list[EcoApp] = field(default_factory=list)
    estados: list[EstadoEntrega] = field(default_factory=list)
    ignorados: dict[str, int] = field(default_factory=dict)

    def ignorar(self, motivo: str, cantidad: int = 1) -> None:
        if cantidad:
            self.ignorados[motivo] = self.ignorados.get(motivo, 0) + cantidad


def _momento(valor: object) -> datetime:
    try:
        return datetime.fromtimestamp(int(str(valor)), tz=UTC)
    except (TypeError, ValueError, OverflowError):
        return datetime.now(tz=UTC)


def _texto(mensaje: dict) -> str | None:
    """El texto legible del mensaje, si tiene: cuerpo, pie de foto o la opción elegida."""
    tipo = mensaje.get("type")
    contenido = mensaje.get(tipo) if isinstance(tipo, str) else None
    if not isinstance(contenido, dict):
        return None
    if tipo == "text":
        return contenido.get("body")
    if tipo in ("image", "video", "document"):
        return contenido.get("caption")
    if tipo == "interactive":
        respuesta = contenido.get("button_reply") or contenido.get("list_reply") or {}
        return respuesta.get("title")
    if tipo == "button":
        return contenido.get("text")
    if tipo == "location":
        partes = [contenido.get("name"), contenido.get("address")]
        return " · ".join(p for p in partes if p) or None
    if tipo == "reaction":
        return contenido.get("emoji")
    return None


def _contactos_por_id(valor: dict) -> dict[str, dict]:
    """El arreglo `contacts` trae nombre de perfil y username; se busca por BSUID o por wa_id."""
    indice: dict[str, dict] = {}
    for contacto in valor.get("contacts") or []:
        for clave in (contacto.get("user_id"), contacto.get("wa_id")):
            if clave:
                indice[str(clave)] = contacto
    return indice


def _leer_estados(lectura: Lectura, linea: str, estados: list) -> None:
    for evento in estados:
        if not isinstance(evento, dict) or not linea or not isinstance(evento.get("id"), str) or not evento["id"]:
            lectura.ignorar("estado_incompleto")
            continue
        estado = ESTADOS_ENTREGA.get(str(evento.get("status")))
        if estado is None:
            lectura.ignorar("estado_desconocido")
            continue
        errores = evento.get("errors")
        codigo = None
        if isinstance(errores, list) and errores and isinstance(errores[0], dict):
            valor = errores[0].get("code")
            if type(valor) is int:
                codigo = valor
        lectura.estados.append(EstadoEntrega(linea, evento["id"], estado, _momento(evento.get("timestamp")), codigo))


def leer(evento: dict) -> Lectura:
    lectura = Lectura()
    if evento.get("object") != "whatsapp_business_account":
        lectura.ignorar(f"objeto:{evento.get('object')}")
        return lectura

    for entrada in evento.get("entry") or []:
        for cambio in entrada.get("changes") or []:
            campo = cambio.get("field")
            valor = cambio.get("value") or {}
            linea = str((valor.get("metadata") or {}).get("phone_number_id") or "")

            if campo == "messages":
                _leer_estados(lectura, linea, valor.get("statuses") or [])
                contactos = _contactos_por_id(valor)
                for mensaje in valor.get("messages") or []:
                    persona = mensaje.get("from_user_id") or mensaje.get("from")
                    if not linea or not persona or not mensaje.get("id"):
                        lectura.ignorar("mensaje_incompleto")
                        continue
                    contacto = contactos.get(str(persona)) or contactos.get(str(mensaje.get("from"))) or {}
                    perfil = contacto.get("profile") or {}
                    referral = mensaje.get("referral") or {}
                    lectura.entrantes.append(
                        Entrante(
                            linea_externo_id=linea,
                            persona_id=str(persona),
                            telefono=mensaje.get("from") or contacto.get("wa_id"),
                            nombre_perfil=perfil.get("name"),
                            username=perfil.get("username"),
                            externo_id=str(mensaje["id"]),
                            momento=_momento(mensaje.get("timestamp")),
                            tipo=TIPOS.get(str(mensaje.get("type")), "otro"),
                            texto=_texto(mensaje),
                            anuncio_id=referral.get("source_id") if referral.get("source_type") == "ad" else None,
                            payload=mensaje,
                        )
                    )

            elif campo == "smb_message_echoes":
                for eco in valor.get("message_echoes") or []:
                    tipo = eco.get("type")
                    if tipo in ("edit", "revoke"):
                        lectura.ignorar(f"eco_{tipo}")  # ediciones y borrados desde la app: más adelante
                        continue
                    persona = eco.get("to_user_id") or eco.get("to")
                    if not linea or not persona or not eco.get("id"):
                        lectura.ignorar("eco_incompleto")
                        continue
                    lectura.ecos.append(
                        EcoApp(
                            linea_externo_id=linea,
                            persona_id=str(persona),
                            telefono=eco.get("to"),
                            externo_id=str(eco["id"]),
                            momento=_momento(eco.get("timestamp")),
                            tipo=TIPOS.get(str(tipo), "otro"),
                            texto=_texto(eco),
                            payload=eco,
                        )
                    )

            else:
                # history y smb_app_state_sync (coexistencia) no se importan (RN-19, RN-47)
                lectura.ignorar(f"campo:{campo}")
    return lectura
