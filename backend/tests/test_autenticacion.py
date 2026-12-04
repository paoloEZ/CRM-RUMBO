"""Inicio de sesión de punta a punta, contra la base real.

Cada prueba corre dentro de una transacción que se deshace al final: los
usuarios y registros de bitácora que crea no quedan en la base.
Necesitan FastAPI, httpx, Argon2 y la base (corren en Docker).
"""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("argon2")
pytest.importorskip("sqlalchemy")

from fastapi import Depends  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.main import aplicacion, app  # noqa: E402
from app.nucleo import autenticacion  # noqa: E402
from app.nucleo.autenticacion import COOKIE, UsuarioActual, requiere_rol  # noqa: E402
from app.nucleo.bd import obtener_motor, obtener_sesion  # noqa: E402
from app.nucleo.contrasenas import hashear  # noqa: E402

CLAVE = "clave-de-prueba-123"


@aplicacion.get("/_prueba/solo-administradoras", include_in_schema=False)
def _solo_administradoras(usuario: UsuarioActual = Depends(requiere_rol("administradora", "admin_tecnico"))):
    return {"ok": usuario.nombre}


@pytest.fixture
def sesion():
    try:
        conexion = obtener_motor().connect()
    except OperationalError:
        pytest.skip("no hay base de datos disponible")
    transaccion = conexion.begin()
    sesion = Session(bind=conexion, join_transaction_mode="create_savepoint")
    yield sesion
    sesion.close()
    transaccion.rollback()
    conexion.close()


@pytest.fixture
def cliente(sesion):
    aplicacion.dependency_overrides[obtener_sesion] = lambda: sesion
    autenticacion.limitador.limpiar("prueba.op@rumbo.test")
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    aplicacion.dependency_overrides.clear()


def _crear(sesion, email, rol="operador", activo=True):
    return sesion.execute(
        text("INSERT INTO usuario (nombre, email, hash_contrasena, rol, activo) VALUES ('Prueba', :e, :h, :r, :a) RETURNING id"),
        {"e": email, "h": hashear(CLAVE), "r": rol, "a": activo},
    ).scalar_one()


def _acciones(sesion, usuario_id):
    return [f[0] for f in sesion.execute(text("SELECT accion FROM auditoria WHERE usuario_id = :u ORDER BY id"), {"u": usuario_id})]


def test_ingreso_correcto_deja_cookie_segura(cliente, sesion):
    uid = _crear(sesion, "prueba.op@rumbo.test")
    r = cliente.post("/auth/ingresar", json={"email": "  Prueba.OP@rumbo.test ", "contrasena": CLAVE})
    assert r.status_code == 200
    assert r.json()["usuario"] == {"id": uid, "nombre": "Prueba", "email": "prueba.op@rumbo.test", "rol": "operador"}
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Max-Age=43200" in cookie
    assert cliente.get("/auth/yo").json()["usuario"]["id"] == uid
    assert _acciones(sesion, uid) == ["sesion.ingreso"]


def test_contrasena_incorrecta_y_correo_desconocido_dan_el_mismo_mensaje(cliente, sesion):
    _crear(sesion, "prueba.op@rumbo.test")
    a = cliente.post("/auth/ingresar", json={"email": "prueba.op@rumbo.test", "contrasena": "otra-clave-xyz"})
    b = cliente.post("/auth/ingresar", json={"email": "prueba.nadie@rumbo.test", "contrasena": "otra-clave-xyz"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json() == {"detail": "Correo o contraseña incorrectos."}
    assert "set-cookie" not in a.headers


def test_usuario_desactivado_no_entra(cliente, sesion):
    uid = _crear(sesion, "prueba.op@rumbo.test", activo=False)
    r = cliente.post("/auth/ingresar", json={"email": "prueba.op@rumbo.test", "contrasena": CLAVE})
    assert r.status_code == 401
    motivo = sesion.execute(text("SELECT detalle->>'motivo' FROM auditoria WHERE usuario_id = :u"), {"u": uid}).scalar_one()
    assert motivo == "inactivo"


def test_desactivar_corta_la_sesion_abierta(cliente, sesion):
    uid = _crear(sesion, "prueba.op@rumbo.test")
    cliente.post("/auth/ingresar", json={"email": "prueba.op@rumbo.test", "contrasena": CLAVE})
    sesion.execute(text("UPDATE usuario SET activo = false WHERE id = :u"), {"u": uid})
    assert cliente.get("/auth/yo").status_code == 401


def test_bloqueo_tras_cinco_fallos(cliente, sesion):
    _crear(sesion, "prueba.op@rumbo.test")
    for _ in range(5):
        cliente.post("/auth/ingresar", json={"email": "prueba.op@rumbo.test", "contrasena": "mal-mal-mal"})
    r = cliente.post("/auth/ingresar", json={"email": "prueba.op@rumbo.test", "contrasena": CLAVE})
    assert r.status_code == 429
    autenticacion.limitador.limpiar("prueba.op@rumbo.test")


def test_permisos_por_rol(cliente, sesion):
    _crear(sesion, "prueba.op@rumbo.test")
    _crear(sesion, "prueba.adm@rumbo.test", rol="administradora")
    assert cliente.get("/_prueba/solo-administradoras").status_code == 401
    cliente.post("/auth/ingresar", json={"email": "prueba.op@rumbo.test", "contrasena": CLAVE})
    assert cliente.get("/_prueba/solo-administradoras").status_code == 403
    cliente.post("/auth/ingresar", json={"email": "prueba.adm@rumbo.test", "contrasena": CLAVE})
    assert cliente.get("/_prueba/solo-administradoras").json() == {"ok": "Prueba"}


def test_salir_borra_la_cookie(cliente, sesion):
    uid = _crear(sesion, "prueba.op@rumbo.test")
    cliente.post("/auth/ingresar", json={"email": "prueba.op@rumbo.test", "contrasena": CLAVE})
    r = cliente.post("/auth/salir")
    assert r.status_code == 204
    assert f'{COOKIE}=""' in r.headers["set-cookie"] or "Max-Age=0" in r.headers["set-cookie"]
    assert cliente.get("/auth/yo").status_code == 401
    assert _acciones(sesion, uid) == ["sesion.ingreso", "sesion.salida"]


def test_cookie_falsa_no_entra(cliente):
    cliente.cookies.set(COOKIE, "eyJ1IjoxLCJyIjoiYWRtaW5fdGVjbmljbyJ9.firma-falsa")
    assert cliente.get("/auth/yo").status_code == 401
