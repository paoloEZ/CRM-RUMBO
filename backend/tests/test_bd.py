"""Integración con la base real: corre dentro de Docker, con la migración aplicada."""

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("psycopg")

from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from app.nucleo import bd  # noqa: E402


@pytest.fixture(scope="module")
def estado():
    try:
        return bd.estado_bd()
    except OperationalError:
        pytest.skip("no hay base de datos disponible")


def test_version_del_esquema(estado):
    assert estado == {"base": "ok", "version_esquema": "t23_precision_jornada"}


def test_sesion_como_crm_app(estado):
    sesion = next(bd.obtener_sesion())
    try:
        usuario, ruta, zona = sesion.execute(
            text("SELECT current_user, current_setting('search_path'), current_setting('TimeZone')")
        ).one()
        assert usuario == "crm_app"
        assert ruta.startswith("crm")
        assert zona == "UTC"
        assert sesion.execute(text("SELECT count(*) FROM sede")).scalar_one() >= 0
    finally:
        sesion.close()
