"""Habilita el informe de jornada y el detalle de pendientes para Metabase."""

from alembic import op

revision = "t23_reportes"
down_revision = "0002"
branch_labels = None
depends_on = None

_FUNCIONES = (
    "crm.fn_operador_conversacion_en(bigint, timestamptz)",
    "crm.fn_operador_contacto_en(bigint, timestamptz)",
)


def upgrade() -> None:
    for funcion in _FUNCIONES:
        # La vista llama a estas funciones con el rol lector. Sus tablas están
        # calificadas con crm y se resuelven con los permisos de su dueño.
        op.execute(f"ALTER FUNCTION {funcion} SECURITY DEFINER SET search_path TO pg_catalog, pg_temp")
        op.execute(f"REVOKE EXECUTE ON FUNCTION {funcion} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {funcion} TO crm_app, metabase_lector")

    op.execute(
        """
        CREATE VIEW crm.rpt_jornada_pendiente AS
        WITH mensajes AS (
            SELECT (m.creado_en AT TIME ZONE 'America/La_Paz')::date AS fecha,
                   c.id AS conversacion_id, c.contacto_id, coalesce(l.sede_id, ld.sede_id) AS sede_id,
                   max(m.creado_en) FILTER (WHERE m.direccion = 'entrante') AS ultimo_entrante,
                   max(m.creado_en) FILTER (
                       WHERE m.direccion = 'saliente' AND m.autor_tipo IN ('operador', 'app')
                   ) AS ultima_respuesta
            FROM crm.mensaje m
            JOIN crm.conversacion c ON c.id = m.conversacion_id
            JOIN crm.linea l ON l.id = c.linea_id
            LEFT JOIN crm.lead ld ON ld.id = c.lead_id
            WHERE m.direccion IN ('entrante', 'saliente')
            GROUP BY 1, 2, 3, 4
        ), pendientes AS (
            SELECT *, crm.fn_operador_conversacion_en(conversacion_id, ultimo_entrante) AS usuario_id
            FROM mensajes
            WHERE ultimo_entrante IS NOT NULL AND (ultima_respuesta IS NULL OR ultima_respuesta < ultimo_entrante)
        )
        SELECT DISTINCT ON (p.fecha, p.usuario_id, p.sede_id, p.contacto_id)
               p.fecha, p.conversacion_id, coalesce(u.nombre, 'Sin asignar') AS funcionario,
               coalesce(s.nombre, 'Otra') AS sede,
               greatest(0, extract(epoch FROM (
                   least((p.fecha + 1)::timestamp AT TIME ZONE 'America/La_Paz', now()) - p.ultimo_entrante
               )))::int AS antiguedad_segundos
        FROM pendientes p
        LEFT JOIN crm.usuario u ON u.id = p.usuario_id
        LEFT JOIN crm.sede s ON s.id = p.sede_id
        ORDER BY p.fecha, p.usuario_id, p.sede_id, p.contacto_id, p.ultimo_entrante DESC, p.conversacion_id
        """
    )
    op.execute("GRANT SELECT ON crm.rpt_jornada_pendiente TO metabase_lector")


def downgrade() -> None:
    op.execute("DROP VIEW crm.rpt_jornada_pendiente")
    for funcion in _FUNCIONES:
        op.execute(f"ALTER FUNCTION {funcion} SECURITY INVOKER RESET search_path")
        op.execute(f"GRANT EXECUTE ON FUNCTION {funcion} TO PUBLIC")
        op.execute(f"REVOKE EXECUTE ON FUNCTION {funcion} FROM crm_app, metabase_lector")
