"""Esquema inicial: diseño v1.6 con sus datos iniciales y permisos.

Revisión: 0001
Anterior: ninguna
Creada: 2026-12-04

Ejecuta tres archivos SQL de `migraciones/sql/`, en una sola transacción:
permisos previos, el esquema congelado (43 tablas, 4 vistas, datos iniciales)
y los permisos sobre vistas y bitácora.
"""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

CARPETA_SQL = Path(__file__).resolve().parent.parent / "sql"
ARCHIVOS = (
    "0001_permisos_antes.sql",
    "0001_esquema_inicial.sql",
    "0001_permisos_despues.sql",
)


def _ejecutar_archivo(nombre: str) -> None:
    sql = (CARPETA_SQL / nombre).read_text(encoding="utf-8")
    if op.get_context().as_sql:
        # Modo sin conexión (`--sql`): se emite el archivo tal cual.
        op.execute(sql)
        return
    # Se usa el cursor del driver (psycopg) sin parámetros: así acepta varias
    # sentencias seguidas y no interpreta los ":" del SQL como parámetros.
    conexion = op.get_bind().connection.driver_connection
    with conexion.cursor() as cursor:
        cursor.execute(sql)


def upgrade() -> None:
    for nombre in ARCHIVOS:
        _ejecutar_archivo(nombre)


def downgrade() -> None:
    raise NotImplementedError(
        "La migración inicial no se revierte. Para empezar de cero: "
        "python scripts/recrear_base.py --si"
    )
