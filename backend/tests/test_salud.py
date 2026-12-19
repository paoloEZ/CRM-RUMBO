"""Aplicación completa: /salud, identificador de solicitud y errores 500.

Necesitan FastAPI y httpx2 (están en la imagen de Docker).
"""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import aplicacion, app  # noqa: E402
from app.nucleo.salud import verificador_bd  # noqa: E402


@pytest.fixture
def cliente():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    aplicacion.dependency_overrides.clear()


def test_salud_con_base(cliente):
    aplicacion.dependency_overrides[verificador_bd] = lambda: lambda: {"base": "ok", "version_esquema": "0001"}
    respuesta = cliente.get("/salud")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "ok" and cuerpo["version_esquema"] == "0001"
    assert respuesta.headers["x-request-id"]


def test_salud_sin_base(cliente):
    def falla():
        raise ConnectionError("sin base")

    aplicacion.dependency_overrides[verificador_bd] = lambda: falla
    respuesta = cliente.get("/salud")
    assert respuesta.status_code == 503
    assert respuesta.json()["estado"] == "degradado"


def test_error_interno_lleva_id_de_solicitud(cliente):
    @aplicacion.get("/_prueba_error")
    def romper():
        raise RuntimeError("falla de prueba")

    respuesta = cliente.get("/_prueba_error", headers={"X-Request-ID": "prueba-500"})
    assert respuesta.status_code == 500
    assert respuesta.json() == {"error": "Ocurrió un error interno.", "id_solicitud": "prueba-500"}
    assert respuesta.headers["x-request-id"] == "prueba-500"


def test_ruta_inexistente(cliente):
    respuesta = cliente.get("/no-existe")
    assert respuesta.status_code == 404
    assert respuesta.headers["x-request-id"]
