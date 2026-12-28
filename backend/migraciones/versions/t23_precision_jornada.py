"""Distingue a funcionarios homónimos y cuenta las inscripciones por lead."""

from pathlib import Path

from alembic import op

revision = "t23_precision_jornada"
down_revision = "t23_reportes"
branch_labels = None
depends_on = None

_SQL = Path(__file__).resolve().parent.parent / "sql"


def upgrade() -> None:
    op.execute((_SQL / "t23_precision_jornada.sql").read_text(encoding="utf-8"))
    op.execute("GRANT SELECT ON crm.rpt_jornada_detalle TO crm_app, metabase_lector")
    # Mantiene las columnas, los permisos y las dependencias de la vista pública de RN-82.
    op.execute(
        """
        CREATE OR REPLACE VIEW crm.rpt_jornada AS
        SELECT fecha, funcionario, sede, hora_inicio, hora_fin,
               messenger_recibidos, whatsapp_recibidos, comentarios_recibidos, tiktok_recibidos,
               otros_recibidos, total_recibidos, respuestas_a_entrantes, seguimientos_enviados,
               contactos_a_base_de_datos, mensajes_de_campania, recuperacion_de_interesados,
               otros_enviados, total_enviados, conversaciones_respondidas, conversaciones_pendientes,
               interesados_nuevos, interesados_en_seguimiento, interesados_con_intencion,
               derivados_a_asesor, inscripciones_verificadas, observaciones
        FROM crm.rpt_jornada_detalle
        """
    )


def downgrade() -> None:
    # La definición anterior pertenece al esquema congelado de 0001.
    inicial = (_SQL / "0001_esquema_inicial.sql").read_text(encoding="utf-8")
    _, _, resto = inicial.partition("CREATE VIEW rpt_jornada AS\n")
    consulta, separador, _ = resto.partition("\nCOMMENT ON VIEW rpt_jornada IS ")
    if not separador:
        raise RuntimeError("No se encontró la definición original de rpt_jornada.")
    op.execute(f"CREATE OR REPLACE VIEW crm.rpt_jornada AS\n{consulta}")
    op.execute("DROP VIEW crm.rpt_jornada_detalle")
