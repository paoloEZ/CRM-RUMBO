"""Cambios de estado de los mensajes salientes de la bandeja."""

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.canales.meta.envio import detalle_error
from app.canales.meta.eventos import EstadoEntrega
from app.modulos.bandeja.asignacion import asignar_siguiente
from app.modulos.bandeja.avisos import Aviso, notificar_conversacion


def bloquear_envio_linea(sesion: Session, linea_externa: str) -> None:
    """Espera el commit del envío si el estado llega antes de que se guarde su wamid."""
    sesion.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:clave, 0))"),
        {"clave": f"whatsapp-envio:{linea_externa}"},
    )


def registrar_respuesta(sesion: Session, conversacion_id: int, momento: datetime) -> None:
    """Registra la respuesta humana y repone el cupo si pasa a esperar al prospecto."""
    operador = sesion.execute(
        text(
            """
            WITH anterior AS (
                SELECT id, estado FROM conversacion WHERE id = :id FOR UPDATE
            )
            UPDATE conversacion c SET
                primera_respuesta_en = CASE WHEN anterior.estado IN ('asignada', 'en_atencion')
                    THEN coalesce(c.primera_respuesta_en, CAST(:momento AS timestamptz))
                    ELSE c.primera_respuesta_en END,
                estado = CASE WHEN anterior.estado IN ('asignada', 'en_atencion')
                    AND CAST(:momento AS timestamptz) >= coalesce(c.ultimo_entrante_en, '-infinity')
                    THEN 'esperando_prospecto' ELSE anterior.estado END,
                ultimo_saliente_en = greatest(c.ultimo_saliente_en, CAST(:momento AS timestamptz))
            FROM anterior WHERE c.id = anterior.id
            RETURNING CASE WHEN anterior.estado IN ('asignada', 'en_atencion')
                AND c.estado = 'esperando_prospecto' THEN c.operador_id END
            """
        ),
        {"momento": momento, "id": conversacion_id},
    ).scalar_one_or_none()
    if operador is not None:
        asignar_siguiente(sesion, operador)


def guardar_estado(sesion: Session, estado: EstadoEntrega) -> bool:
    """Vincula el estado a una salida de esa línea sin retroceder de entregado o leído."""
    bloquear_envio_linea(sesion, estado.linea_externo_id)
    conversacion = sesion.execute(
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
            RETURNING m.conversacion_id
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
    if conversacion is None:
        return False
    notificar_conversacion(sesion, conversacion, Aviso.CHAT)
    return True
