"""Conexión a PostgreSQL con SQLAlchemy 2 (sesiones síncronas).

Se eligen sesiones síncronas porque FastAPI corre los endpoints síncronos en un
pool de hilos y el volumen es bajo (RNF-02): el código queda más simple de
leer y de depurar. El tiempo real (WebSocket, T-17) es asíncrono y no comparte
estas sesiones.

El backend se conecta como `crm_app`, que ya tiene `search_path = crm, public`.
"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.nucleo.config import obtener_config

_motor: Engine | None = None
_fabrica: sessionmaker[Session] | None = None


def obtener_motor() -> Engine:
    global _motor, _fabrica
    if _motor is None:
        _motor = create_engine(
            obtener_config().database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            connect_args={
                "application_name": "rumbo-backend",
                "options": "-c timezone=UTC",  # la base guarda UTC; se muestra en America/La_Paz
            },
        )
        _fabrica = sessionmaker(bind=_motor, expire_on_commit=False)
    return _motor


def obtener_sesion() -> Iterator[Session]:
    """Dependencia de FastAPI: una sesión por solicitud, cerrada al terminar."""
    obtener_motor()
    assert _fabrica is not None
    with _fabrica() as sesion:
        yield sesion


def estado_bd() -> dict[str, str | None]:
    """Prueba la conexión y devuelve la versión del esquema aplicada por Alembic."""
    with obtener_motor().connect() as conexion:
        version = conexion.execute(text("SELECT version_num FROM crm.alembic_version")).scalar_one_or_none()
    return {"base": "ok", "version_esquema": version}


def cerrar_motor() -> None:
    global _motor, _fabrica
    if _motor is not None:
        _motor.dispose()
    _motor, _fabrica = None, None
