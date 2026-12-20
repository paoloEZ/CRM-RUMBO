"""Cambios de estado de los mensajes salientes de la bandeja."""

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.canales.meta.envio import detalle_error
from app.canales.meta.eventos import EstadoEntrega


def bloquear_envio_linea(sesion: Session, linea_externa: str) -> None:
    """Espera el commit del envío si el estado llega antes de que se guarde su wamid."""
    sesion.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:clave, 0))"),
        {"clave": f"whatsapp-envio:{linea_externa}"},
    )


def registrar_respuesta(sesion: Session, conversacion_id: int, momento: datetime) -> None:
    """Una respuesta humana cuenta para RN-05 y actualiza el estado según RN-13."""
    sesion.execute(
        text(
            "UPDATE conversacion SET "
            "primera_respuesta_en = CASE WHEN estado IN ('asignada', 'en_atencion') "
            "  THEN coalesce(primera_respuesta_en, CAST(:momento AS timestamptz)) ELSE primera_respuesta_en END, "
            "estado = CASE WHEN estado IN ('asignada', 'en_atencion') "
            "  AND CAST(:momento AS timestamptz) >= coalesce(ultimo_entrante_en, '-infinity') "
            "  THEN 'esperando_prospecto' ELSE estado END, "
            "ultimo_saliente_en = GREATEST(ultimo_saliente_en, CAST(:momento AS timestamptz)) "
            "WHERE id = :id"
        ),
        {"momento": momento, "id": conversacion_id},
    )


def guardar_estado(sesion: Session, estado: EstadoEntrega) -> bool:
    """Vincula el estado a una salida de esa línea sin retroceder de entregado o leído."""
    bloquear_envio_linea(sesion, estado.linea_externo_id)
    return (
        sesion.execute(
            text(
                """
            UPDATE mensaje m SET
                estado_entrega = CASE
                    WHEN :estado = 'leido' THEN 'leido'
                    WHEN :estado = 'entregado' AND m.estado_entrega <> 'leido' THEN 'entregado'
                    WHEN :estado = 'fallido' AND m.estado_entrega IN ('pendiente', 'enviado') THEN 'fallido'
                    WHEN :estado = 'enviado' AND m.estado_entrega = 'pendiente' THEN 'enviado'
                    ELSE m.estado_entrega END,
                entregado_en = CASE WHEN :estado = 'entregado'
                    THEN LEAST(m.entregado_en, CAST(:momento AS timestamptz)) ELSE m.entregado_en END,
                leido_en = CASE WHEN :estado = 'leido'
                    THEN LEAST(m.leido_en, CAST(:momento AS timestamptz)) ELSE m.leido_en END,
                error_detalle = CASE
                    WHEN :estado IN ('entregado', 'leido') THEN NULL
                    WHEN :estado = 'fallido' AND m.estado_entrega IN ('pendiente', 'enviado') THEN :error
                    ELSE m.error_detalle END
            FROM conversacion c JOIN linea l ON l.id = c.linea_id
            WHERE m.conversacion_id = c.id AND m.direccion = 'saliente'
                AND m.externo_id = :externo AND l.canal = 'whatsapp' AND l.externo_id = :linea
            RETURNING m.id
            """
            ),
            {
                "estado": estado.estado,
                "momento": estado.momento,
                "error": detalle_error(estado.codigo_error),
                "externo": estado.externo_id,
                "linea": estado.linea_externo_id,
            },
        ).scalar_one_or_none()
        is not None
    )
