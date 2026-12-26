"""Publica invalidaciones de bandeja dentro de la transacción que cambia los datos."""

from enum import StrEnum

from sqlalchemy import text
from sqlalchemy.orm import Session


class Aviso(StrEnum):
    MENSAJE = "mensaje_nuevo"
    ASIGNACION = "asignacion"
    REASIGNACION = "reasignacion"
    CIERRE = "cierre"
    CHAT = "chat_actualizado"
    BANDEJA = "bandeja_actualizada"
    SINCRONIZAR = "sincronizar"


def notificar(sesion: Session, usuario_id: int, tipo: Aviso) -> None:
    """PostgreSQL entrega NOTIFY solo tras confirmar esta transacción."""
    sesion.execute(
        text("SELECT pg_notify('rumbo_bandeja', :aviso)"),
        {"aviso": f"{tipo}:{usuario_id}"},
    )


def notificar_conversacion(sesion: Session, conversacion_id: int, tipo: Aviso) -> None:
    sesion.execute(
        text(
            """
            SELECT pg_notify('rumbo_bandeja', :tipo || ':' || CAST(operador_id AS text))
            FROM conversacion WHERE id = :id AND operador_id IS NOT NULL
            """
        ),
        {"id": conversacion_id, "tipo": tipo.value},
    )


def notificar_entrada(sesion: Session, conversacion_id: int) -> None:
    notificar_conversacion(sesion, conversacion_id, Aviso.MENSAJE)


def notificar_visibilidad(sesion: Session, sede_id: int | None, *, cola: bool, vencida: bool = False) -> None:
    """Invalida la vista de supervisión y las bandejas que pueden ver la cola o la vencida."""
    sesion.execute(
        text(
            """
            SELECT pg_notify('rumbo_bandeja', :tipo || ':' || CAST(u.id AS text))
            FROM usuario u
            WHERE u.activo AND (
                u.rol = 'administradora' OR (u.rol = 'operador' AND (
                    :vencida OR (:cola AND (
                        CAST(:sede AS integer) IS NULL
                        OR EXISTS (SELECT 1 FROM usuario_sede us WHERE us.usuario_id = u.id AND us.sede_id = :sede)
                        OR EXISTS (SELECT 1 FROM parametro
                                   WHERE clave = 'asignacion.desborde_activo' AND valor = 'true'::jsonb)
                    ))
                ))
            )
            """
        ),
        {"tipo": Aviso.BANDEJA.value, "sede": sede_id, "cola": cola, "vencida": vencida},
    )


def notificar_cambios_cola(sesion: Session, ids: list[int]) -> None:
    sedes = sesion.scalars(
        text(
            """
            SELECT DISTINCT coalesce(l.sede_id, ld.sede_id) FROM conversacion c
            JOIN linea l ON l.id = c.linea_id LEFT JOIN lead ld ON ld.id = c.lead_id
            WHERE c.id = ANY(:ids)
            """
        ),
        {"ids": ids},
    )
    for sede in sedes.all():
        notificar_visibilidad(sesion, sede, cola=True)
