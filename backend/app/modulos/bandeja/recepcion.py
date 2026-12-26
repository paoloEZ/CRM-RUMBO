"""Guardar en la base lo que llega por WhatsApp (T-12).

Por cada mensaje entrante:

1. Se busca la línea por su `phone_number_id`. Si no está registrada, el
   mensaje se ignora (con un aviso en el log): ver `scripts/registrar_linea.py`.
2. Se encuentra o crea el contacto (RN-31): primero por su BSUID, después por
   el teléfono que manda WhatsApp, y si no existe se crea. El nombre de perfil
   se guarda en la identidad, nunca en la ficha.
3. Si el mensaje ya estaba guardado (Meta reintenta), no se hace nada (RN-17).
4. Se usa la conversación abierta del contacto en esa línea o se abre una
   nueva en la cola (RN-12).
5. Se guarda el mensaje y se actualiza el estado: si la conversación esperaba
   al prospecto, pasa a `en_atencion` (RN-13).

Los ecos de la app (coexistencia, RN-19) se guardan con autor `app` en la
conversación abierta; cuentan como respuesta humana. Si no hay conversación
abierta, van a la última que tuvo el contacto en esa línea; si nunca escribió,
se ignoran (el historial anterior al CRM no se importa, RN-47).

Cada mensaje va en su propia transacción. Un candado por persona (advisory
lock de PostgreSQL) ordena los mensajes simultáneos de la misma persona, así
no se crean dos contactos ni dos conversaciones.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import text
from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from app.canales.meta.eventos import EcoApp, Entrante, EstadoEntrega, Lectura
from app.modulos.bandeja.asignacion import asignar_conversacion, bloquear_reparto, devolver_por_desconexion
from app.modulos.bandeja.avisos import (
    Aviso,
    notificar,
    notificar_cambios_cola,
    notificar_conversacion,
    notificar_entrada,
)
from app.modulos.bandeja.horario import en_horario
from app.modulos.bandeja.mensajes import guardar_estado, registrar_respuesta
from app.modulos.leads.etapas import vincular_y_reactivar
from app.nucleo.telefonos import normalizar_telefono

registro = logging.getLogger("rumbo.recepcion")

Resultado = Literal["guardado", "duplicado", "sin_linea", "sin_conversacion", "sin_mensaje"]


@dataclass(frozen=True)
class Guardado:
    resultado: Resultado
    conversacion_id: int | None = None
    mensaje_id: int | None = None
    conversacion_nueva: bool = False


def telefono_whatsapp(wa_id: str | None) -> str | None:
    """El número que manda WhatsApp ya está verificado por WhatsApp: se pasa a E.164."""
    if not wa_id:
        return None
    resultado = normalizar_telefono("+" + str(wa_id).lstrip("+"))
    return resultado.e164


def _candado(sesion: Session, clave: str) -> None:
    sesion.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:clave, 0))"), {"clave": clave})


def _linea(sesion: Session, externo_id: str) -> int | None:
    return sesion.execute(
        text("SELECT id FROM linea WHERE canal = 'whatsapp' AND externo_id = :externo AND activa"),
        {"externo": externo_id},
    ).scalar_one_or_none()


def _contacto_vigente(sesion: Session, contacto_id: int) -> int:
    """Si el contacto fue fusionado en otro (HU-18), se usa el que quedó."""
    for _ in range(10):
        destino = sesion.execute(
            text("SELECT fusionado_en_id FROM contacto WHERE id = :id"), {"id": contacto_id}
        ).scalar_one_or_none()
        if destino is None:
            return contacto_id
        contacto_id = destino
    return contacto_id


def _buscar_contacto(sesion: Session, persona_id: str, telefono: str | None) -> int | None:
    contacto_id = sesion.execute(
        text("SELECT contacto_id FROM contacto_identidad WHERE canal = 'whatsapp' AND externo_id = :persona"),
        {"persona": persona_id},
    ).scalar_one_or_none()
    if contacto_id is None and telefono:
        contacto_id = sesion.execute(
            text("SELECT id FROM contacto WHERE telefono_e164 = :telefono"), {"telefono": telefono}
        ).scalar_one_or_none()
    return None if contacto_id is None else _contacto_vigente(sesion, contacto_id)


def _contacto_para(sesion: Session, m: Entrante, telefono: str | None) -> int:
    """Encuentra o crea el contacto y deja al día su identidad de WhatsApp (RN-31)."""
    identidad = (
        sesion.execute(
            text(
                "SELECT id, contacto_id, nombre_perfil, username FROM contacto_identidad "
                "WHERE canal = 'whatsapp' AND externo_id = :persona"
            ),
            {"persona": m.persona_id},
        )
        .mappings()
        .one_or_none()
    )

    if identidad is not None:
        contacto_id = identidad["contacto_id"]
        if (m.nombre_perfil and m.nombre_perfil != identidad["nombre_perfil"]) or (
            m.username and m.username != identidad["username"]
        ):
            sesion.execute(
                text(
                    "UPDATE contacto_identidad SET nombre_perfil = coalesce(:nombre, nombre_perfil), "
                    "username = coalesce(:username, username) WHERE id = :id"
                ),
                {"nombre": m.nombre_perfil, "username": m.username, "id": identidad["id"]},
            )
    else:
        contacto_id = None
        if telefono:
            contacto_id = sesion.execute(
                text("SELECT id FROM contacto WHERE telefono_e164 = :telefono"), {"telefono": telefono}
            ).scalar_one_or_none()
        if contacto_id is None:
            contacto_id = sesion.execute(
                text("INSERT INTO contacto (telefono_e164) VALUES (:telefono) RETURNING id"), {"telefono": telefono}
            ).scalar_one()
        sesion.execute(
            text(
                "INSERT INTO contacto_identidad (contacto_id, canal, externo_id, nombre_perfil, username) "
                "VALUES (:contacto, 'whatsapp', :persona, :nombre, :username)"
            ),
            {"contacto": contacto_id, "persona": m.persona_id, "nombre": m.nombre_perfil, "username": m.username},
        )

    contacto_id = _contacto_vigente(sesion, contacto_id)
    if telefono:
        # Un contacto que llegó sin teléfono lo completa cuando WhatsApp lo manda, si nadie más lo tiene
        sesion.execute(
            text(
                "UPDATE contacto SET telefono_e164 = :telefono WHERE id = :id AND telefono_e164 IS NULL "
                "AND NOT EXISTS (SELECT 1 FROM contacto WHERE telefono_e164 = :telefono)"
            ),
            {"telefono": telefono, "id": contacto_id},
        )
    return contacto_id


def _ya_guardado(sesion: Session, externo_id: str) -> bool:
    return (
        sesion.execute(text("SELECT 1 FROM mensaje WHERE externo_id = :externo"), {"externo": externo_id}).first()
        is not None
    )


def _conversacion_abierta(sesion: Session, contacto_id: int, linea_id: int) -> Row | None:
    return sesion.execute(
        text(
            "SELECT id, estado FROM conversacion WHERE contacto_id = :contacto AND linea_id = :linea "
            "AND estado <> 'cerrada' FOR UPDATE"
        ),
        {"contacto": contacto_id, "linea": linea_id},
    ).one_or_none()


def _insertar_mensaje(
    sesion: Session, conversacion_id: int, m: Entrante | EcoApp, direccion: str, autor: str, estado: str
) -> int:
    return sesion.execute(
        text(
            "INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, tipo, texto, externo_id, "
            "estado_entrega, creado_en, payload) "
            "VALUES (:conversacion, :direccion, :autor, :tipo, :texto, :externo, :estado, :momento, "
            "CAST(:payload AS jsonb)) RETURNING id"
        ),
        {
            "conversacion": conversacion_id,
            "direccion": direccion,
            "autor": autor,
            "tipo": m.tipo,
            "texto": m.texto,
            "externo": m.externo_id,
            "estado": estado,
            "momento": m.momento,
            "payload": json.dumps(m.payload, ensure_ascii=False),
        },
    ).scalar_one()


def guardar_entrante(sesion: Session, m: Entrante) -> Guardado:
    linea_id = _linea(sesion, m.linea_externo_id)
    if linea_id is None:
        return Guardado("sin_linea")
    telefono = telefono_whatsapp(m.telefono)
    _candado(sesion, "whatsapp:" + m.persona_id)
    if telefono:
        _candado(sesion, "telefono:" + telefono)
    if _ya_guardado(sesion, m.externo_id):
        return Guardado("duplicado")

    contacto_id = _contacto_para(sesion, m, telefono)
    conversacion = _conversacion_abierta(sesion, contacto_id, linea_id)
    if conversacion is None:
        conversacion_id = sesion.execute(
            text(
                "INSERT INTO conversacion (contacto_id, linea_id, abierta_en, referral_anuncio_id, "
                "abierta_fuera_de_horario) "
                "VALUES (:contacto, :linea, :momento, :anuncio, :fuera_de_horario) RETURNING id"
            ),
            {
                "contacto": contacto_id,
                "linea": linea_id,
                "momento": m.momento,
                "anuncio": m.anuncio_id,
                "fuera_de_horario": not en_horario(sesion, m.momento),
            },
        ).scalar_one()
    else:
        conversacion_id = conversacion.id
        if conversacion.estado == "esperando_prospecto":
            # La desconexión explícita no bloquea las conversaciones que siguen en espera.
            bloquear_reparto(sesion)

    mensaje_id = _insertar_mensaje(sesion, conversacion_id, m, "entrante", "prospecto", "recibido")
    # RN-13: si esperaba al prospecto y este mensaje es posterior a la última respuesta, le deben respuesta
    estado, operador = sesion.execute(
        text(
            "UPDATE conversacion SET "
            "estado = CASE WHEN estado = 'esperando_prospecto' "
            "  AND CAST(:momento AS timestamptz) >= coalesce(ultimo_saliente_en, '-infinity') "
            "  THEN 'en_atencion' ELSE estado END, "
            "ultimo_entrante_en = GREATEST(ultimo_entrante_en, CAST(:momento AS timestamptz)) "
            "WHERE id = :id RETURNING estado, operador_id"
        ),
        {"momento": m.momento, "id": conversacion_id},
    ).one()
    if conversacion is None:
        # En una conversación nueva el reparto debe bloquearse antes que el lead.
        bloquear_reparto(sesion)
    vincular_y_reactivar(sesion, conversacion_id, contacto_id, m.momento)
    if conversacion is None:
        asignar_conversacion(sesion, conversacion_id)
    elif conversacion.estado == "esperando_prospecto" and estado == "en_atencion":
        desconectado = sesion.scalar(
            text("SELECT estado_disponibilidad = 'desconectado' FROM usuario WHERE id = :id"), {"id": operador}
        )
        if desconectado:
            ahora = datetime.now(UTC)
            devolver_por_desconexion(sesion, [conversacion_id], ahora)
            asignar_conversacion(sesion, conversacion_id, ahora=ahora, continuidad=False)
            notificar(sesion, operador, Aviso.REASIGNACION)
            notificar_cambios_cola(sesion, [conversacion_id])
    return Guardado("guardado", conversacion_id, mensaje_id, conversacion is None)


def guardar_eco(sesion: Session, e: EcoApp) -> Guardado:
    linea_id = _linea(sesion, e.linea_externo_id)
    if linea_id is None:
        return Guardado("sin_linea")
    telefono = telefono_whatsapp(e.telefono)
    _candado(sesion, "whatsapp:" + e.persona_id)
    if _ya_guardado(sesion, e.externo_id):
        return Guardado("duplicado")

    contacto_id = _buscar_contacto(sesion, e.persona_id, telefono)
    if contacto_id is None:
        return Guardado("sin_conversacion")
    conversacion = _conversacion_abierta(sesion, contacto_id, linea_id)
    if conversacion is None:
        conversacion_id = sesion.execute(
            text(
                "SELECT id FROM conversacion WHERE contacto_id = :contacto AND linea_id = :linea "
                "ORDER BY abierta_en DESC LIMIT 1"
            ),
            {"contacto": contacto_id, "linea": linea_id},
        ).scalar_one_or_none()
        if conversacion_id is None:
            return Guardado("sin_conversacion")
    else:
        conversacion_id = conversacion.id

    mensaje_id = _insertar_mensaje(sesion, conversacion_id, e, "saliente", "app", "enviado")
    # RN-19: cuenta como respuesta humana (detiene la primera respuesta y aplica RN-13).
    # En la cola o cerrada no cambia el estado; quien la reciba verá lo respondido.
    registrar_respuesta(sesion, conversacion_id, e.momento)
    notificar_conversacion(sesion, conversacion_id, Aviso.CHAT)
    return Guardado("guardado", conversacion_id, mensaje_id)


def procesar(sesion: Session, lectura: Lectura) -> dict[str, int]:
    """Guarda todo lo leído, cada mensaje en su transacción. Devuelve un resumen sin datos personales."""
    resumen: dict[str, int] = {}

    def contar(clave: str) -> None:
        resumen[clave] = resumen.get(clave, 0) + 1

    pendientes: list[tuple[str, Entrante | EcoApp | EstadoEntrega]] = [("entrante", m) for m in lectura.entrantes]
    pendientes += [("eco", e) for e in lectura.ecos]
    pendientes += [("estado", e) for e in lectura.estados]
    for clase, item in pendientes:
        try:
            if isinstance(item, Entrante):
                guardado = guardar_entrante(sesion, item)
                if guardado.resultado == "guardado" and guardado.conversacion_id is not None:
                    notificar_entrada(sesion, guardado.conversacion_id)
            elif isinstance(item, EcoApp):
                guardado = guardar_eco(sesion, item)
            else:
                guardado = Guardado("guardado" if guardar_estado(sesion, item) else "sin_mensaje")
            sesion.commit()
        except Exception:
            sesion.rollback()
            raise
        contar(f"{clase}_{guardado.resultado}")
        if guardado.resultado == "sin_linea":
            registro.warning(
                "mensaje para una línea no registrada", extra={"datos": {"phone_number_id": item.linea_externo_id}}
            )
        if guardado.conversacion_nueva:
            contar("conversaciones_nuevas")
    for motivo, cantidad in lectura.ignorados.items():
        resumen[f"ignorado_{motivo}"] = cantidad
    return resumen
