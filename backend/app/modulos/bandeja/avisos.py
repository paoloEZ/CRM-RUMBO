"""Publica invalidaciones de bandeja dentro de la transacción que cambia los datos."""

from enum import StrEnum

from sqlalchemy import text
from sqlalchemy.orm import Session


class Aviso(StrEnum):
    MENSAJE = "mensaje_nuevo"
    ASIGNACION = "asignacion"
    REASIGNACION = "reasignacion"
    CIERRE = "cierre"
    SINCRONIZAR = "sincronizar"


def notificar(sesion: Session, usuario_id: int, tipo: Aviso) -> None:
    """PostgreSQL entrega NOTIFY solo tras confirmar esta transacción."""
    sesion.execute(
        text("SELECT pg_notify('rumbo_bandeja', :aviso)"),
        {"aviso": f"{tipo}:{usuario_id}"},
    )


def notificar_entrada(sesion: Session, conversacion_id: int) -> None:
    sesion.execute(
        text(
            """
            SELECT pg_notify('rumbo_bandeja', :tipo || ':' || CAST(operador_id AS text))
            FROM conversacion WHERE id = :id AND operador_id IS NOT NULL
            """
        ),
        {"id": conversacion_id, "tipo": Aviso.MENSAJE.value},
    )
