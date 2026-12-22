"""Primer recorrido de P09 en PostgreSQL, con archivos y usuarios ficticios."""

from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import text

from app.main import aplicacion, app
from app.modulos.importaciones import api
from app.nucleo.autenticacion import COOKIE
from app.nucleo.bd import obtener_sesion
from app.nucleo.config import obtener_config
from app.nucleo.tokens import crear_token

RUTA = "/importaciones/contactos/vista-previa"
CSV = """Base ficticia

;Nombre;Nombre;;Teléfono;Sede;Colegio;Historial
;Prueba;Uno;;70001001;Campus Florida;Colegio Ficticio;Seguimiento antiguo
;Prueba;Dos;;70001001;Campus Florida;Colegio Ficticio;Seguimiento antiguo
;Prueba;Tres;;70001002;Sede Ficticia;Otros;Seguimiento antiguo
;Prueba;Cuatro;;24000000;Otros;;
;Prueba;Cinco;;No tiene;;;
""".encode()


@pytest.fixture
def cliente(sesion):
    aplicacion.dependency_overrides[obtener_sesion] = lambda: sesion
    try:
        with TestClient(app) as conexion:
            yield conexion
    finally:
        aplicacion.dependency_overrides.pop(obtener_sesion, None)


def _entrar(cliente, sesion, rol):
    uid = sesion.scalar(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Prueba Ficticia', :correo, 'hash-ficticio', :rol) RETURNING id"
        ),
        {"correo": f"{rol}.t10@rumbo.test", "rol": rol},
    )
    token = crear_token(
        uid, rol, datetime.now(UTC), timedelta(hours=12), obtener_config().secreto_sesion.get_secret_value()
    )
    cliente.cookies.set(COOKIE, token)
    return uid


@pytest.mark.parametrize(("rol", "estado"), [(None, 401), ("operador", 403), ("admin_tecnico", 403)])
def test_vista_previa_solo_para_administradoras(cliente, sesion, rol, estado):
    if rol:
        _entrar(cliente, sesion, rol)
    respuesta = cliente.post(RUTA, params={"formato": "csv"}, content=CSV)
    assert respuesta.status_code == estado
    assert "Base ficticia" not in respuesta.text


def test_cambiar_rol_corta_acceso_con_la_misma_cookie(cliente, sesion):
    uid = _entrar(cliente, sesion, "administradora")
    sesion.execute(text("UPDATE crm.usuario SET rol = 'operador' WHERE id = :id"), {"id": uid})
    assert cliente.post(RUTA, params={"formato": "csv"}, content=CSV).status_code == 403


def test_csv_con_previa_y_revision_por_fila_sin_escrituras(cliente, sesion):
    _entrar(cliente, sesion, "administradora")
    sesion.execute(text("INSERT INTO crm.contacto (nombre, telefono_e164) VALUES ('Prueba Ficticia', '+59170001001')"))
    sesion.execute(
        text(
            "INSERT INTO crm.unidad_educativa (nombre, localidad) "
            "VALUES ('Colegio Ficticio', 'Localidad A'), ('Colegio Ficticio', 'Localidad B')"
        )
    )
    consultas = [
        text("SELECT count(*) FROM crm.contacto"),
        text("SELECT count(*) FROM crm.alias_catalogo"),
        text("SELECT count(*) FROM crm.importacion"),
    ]
    anterior = [sesion.scalar(consulta) for consulta in consultas]

    respuesta = cliente.post(RUTA, params={"formato": "csv"}, content=CSV)
    assert respuesta.status_code == 200, respuesta.text
    previa = respuesta.json()
    assert previa["fila_encabezado"] == 3
    assert [columna["numero"] for columna in previa["columnas"]] == [2, 3, 5, 6, 7, 8]
    assert previa["columnas"][-1]["campo"] is None
    assert previa["muestra"][0]["nombre"] == "Prueba Uno"
    assert previa["conteo"] == {"existente": 1, "duplicada": 1, "nueva": 1, "revision_telefono": 1, "error_telefono": 1}
    assert [(x["fila"], x["tipo"], x["estado"]) for x in previa["revisiones"]] == [
        (4, "unidad_educativa", "ambigua"),
        (5, "unidad_educativa", "ambigua"),
        (6, "sede", "desconocida"),
    ]
    opciones = previa["opciones"]["unidad_educativa"]
    assert [opcion["contexto"] for opcion in opciones] == ["Localidad A", "Localidad B"]
    assert previa["revisiones"][0]["candidatos"] == [opcion["id"] for opcion in opciones]
    assert previa["revisiones"][2]["candidatos"] is None
    assert anterior == [sesion.scalar(consulta) for consulta in consultas]


def test_excel_permite_elegir_hoja_encabezado_y_mapeo(cliente, sesion):
    _entrar(cliente, sesion, "administradora")
    libro = Workbook()
    libro.active.title = "Primera hoja"
    segunda = libro.create_sheet("Base ficticia")
    segunda.append([None, "Tercero", None, None])
    segunda.append([None, "Dato A", "Dato B", "Dato C"])
    segunda.append([None, "Prueba", 70001001, "Ficticia"])
    oculto = libro.create_sheet("Oculta")
    oculto.sheet_state = "hidden"
    archivo = BytesIO()
    libro.save(archivo)
    libro.close()
    sin_hoja = cliente.post(RUTA, params={"formato": "xlsx"}, content=archivo.getvalue())
    assert sin_hoja.status_code == 200, sin_hoja.text
    assert sin_hoja.json()["hoja"] == "Base ficticia"

    respuesta = cliente.post(
        RUTA,
        params={
            "formato": "xlsx",
            "hoja": "Base ficticia",
            "fila_encabezado": 2,
            "mapeo": '{"2":"nombre","3":"telefono","4":"nombre"}',
        },
        content=archivo.getvalue(),
    )
    assert respuesta.status_code == 200, respuesta.text
    previa = respuesta.json()
    assert previa["hojas"] == ["Primera hoja", "Base ficticia"]
    assert previa["hoja"] == "Base ficticia"
    assert previa["muestra"][0]["nombre"] == "Prueba Ficticia"
    assert previa["muestra"][0]["telefono"]["e164"] == "+59170001001"


@pytest.mark.parametrize(
    "parametros",
    [{"formato": "xlsx"}, {"formato": "csv", "mapeo": '{"0":"telefono"}'}, {"formato": "csv", "fila_encabezado": 2}],
)
def test_error_de_archivo_o_configuracion_cliente(cliente, sesion, parametros):
    _entrar(cliente, sesion, "administradora")
    assert cliente.post(RUTA, params=parametros, content=CSV).status_code == 422


def test_rechaza_archivo_que_excede_el_limite(cliente, sesion, monkeypatch):
    _entrar(cliente, sesion, "administradora")
    monkeypatch.setattr(api, "MAX_ARCHIVO", 32)
    assert cliente.post(RUTA, params={"formato": "csv"}, content=CSV).status_code == 413
