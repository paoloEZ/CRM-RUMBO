"""Entorno de Alembic para Rumbo.

Las migraciones corren como `crm_migraciones`, el dueño del esquema `crm`
(infra/postgres/init/01-roles-y-bases.sh). La tabla de versiones de Alembic
también vive en `crm`, porque ese rol no puede crear nada en `public`.
"""

import os

from alembic import context
from sqlalchemy import create_engine, pool

ESQUEMA = "crm"


def url_migraciones() -> str:
    url = os.environ.get("DATABASE_URL_MIGRACIONES")
    if not url:
        raise RuntimeError("Falta DATABASE_URL_MIGRACIONES (ver .env.example).")
    return url


def correr_sin_conexion() -> None:
    """Genera el SQL sin conectarse (`alembic upgrade head --sql`)."""
    context.configure(
        url=url_migraciones(),
        literal_binds=True,
        version_table_schema=ESQUEMA,
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def correr_con_conexion() -> None:
    motor = create_engine(url_migraciones(), poolclass=pool.NullPool)
    with motor.connect() as conexion:
        context.configure(
            connection=conexion,
            version_table_schema=ESQUEMA,
            transaction_per_migration=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    correr_sin_conexion()
else:
    correr_con_conexion()
