"""Configuración común de las pruebas.

Las variables mínimas se fijan antes de importar la aplicación. Dentro de
Docker ya vienen del `.env` y se respetan (setdefault).
"""

import os

os.environ.setdefault("ENTORNO", "pruebas")
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://crm_app:x@localhost:5432/crm")
os.environ.setdefault("SECRETO_SESION", "secreto-de-pruebas")
os.environ.setdefault("LOG_FORMATO", "json")


import pytest  # noqa: E402


@pytest.fixture
def sesion():
    """Sesión contra la base real dentro de una transacción que se deshace al final.

    Los `commit()` del código se vuelven savepoints: nada queda en la base.
    Si no hay base (fuera de Docker), la prueba se salta.
    """
    pytest.importorskip("sqlalchemy")
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session

    from app.nucleo.bd import obtener_motor

    try:
        conexion = obtener_motor().connect()
    except OperationalError:
        pytest.skip("no hay base de datos disponible")
    with conexion:
        # TestClient puede cerrar el pool de la app antes de que termine el fixture.
        conexion.detach()
        transaccion = conexion.begin()
        try:
            with Session(bind=conexion, join_transaction_mode="create_savepoint") as sesion:
                yield sesion
        finally:
            transaccion.rollback()
