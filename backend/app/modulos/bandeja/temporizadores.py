"""Operaciones de los temporizadores de bandeja (T-16)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.bandeja.asignacion import bloquear_reparto


def cerrar_por_inactividad(sesion: Session, *, ahora: datetime | None = None) -> int:
    """Cierra un lote de conversaciones inactivas y devuelve cuántas cerró (RN-15)."""
    bloquear_reparto(sesion)
    ahora = (ahora if ahora is not None else datetime.now(UTC)).astimezone(UTC)
    horas = sesion.execute(text("SELECT valor FROM parametro WHERE clave = 'cierre.inactividad_horas'")).scalar_one()
    try:
        corte = ahora - timedelta(hours=horas)
    except OverflowError:
        # La espera configurada supera todo el intervalo representable para un entrante.
        return 0

    cerradas = sesion.execute(
        text(
            """
            WITH pendientes AS (
                SELECT id FROM conversacion
                WHERE estado = 'esperando_prospecto' AND ultimo_entrante_en <= :corte
                ORDER BY ultimo_entrante_en, id LIMIT 100
                FOR UPDATE SKIP LOCKED
            )
            UPDATE conversacion c SET
                estado = 'cerrada', cerrada_en = :ahora, motivo_cierre = 'sin_respuesta', cerrada_por = NULL
            FROM pendientes p
            WHERE c.id = p.id
            RETURNING c.id, c.lead_id
            """
        ),
        {"corte": corte, "ahora": ahora},
    ).all()
    if not cerradas:
        return 0

    sesion.execute(
        text(
            """
            UPDATE conversacion_asignacion SET fin = :ahora, motivo_fin = 'cierre'
            WHERE conversacion_id = ANY(:ids) AND fin IS NULL
            """
        ),
        {"ids": [c.id for c in cerradas], "ahora": ahora},
    )
    leads = sorted({c.lead_id for c in cerradas if c.lead_id is not None})
    if leads:
        sesion.execute(
            text(
                """
                WITH activas AS (
                    SELECT id, etapa FROM lead
                    WHERE id = ANY(:ids) AND etapa NOT IN ('inscrito', 'perdido', 'en_espera')
                    ORDER BY id FOR UPDATE
                ), cambios AS (
                    UPDATE lead l SET etapa = 'en_espera', etapa_cambiada_en = :ahora
                    FROM activas a WHERE l.id = a.id
                    RETURNING l.id, a.etapa
                )
                INSERT INTO lead_etapa_historial (lead_id, etapa_anterior, etapa_nueva, origen, creado_en)
                SELECT id, etapa, 'en_espera', 'sistema', :ahora FROM cambios
                """
            ),
            {"ids": leads, "ahora": ahora},
        )
    return len(cerradas)
