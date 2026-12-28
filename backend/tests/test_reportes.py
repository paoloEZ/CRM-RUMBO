"""Informe P10 con PostgreSQL y lectura del libro exportado."""

from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import text

from app.main import aplicacion, app
from app.modulos.reportes.api import crear_motor, obtener_fuente
from app.nucleo.autenticacion import COOKIE
from app.nucleo.bd import obtener_sesion
from app.nucleo.config import obtener_config
from app.nucleo.tokens import crear_token

RUTA = "/reportes/jornada"
RANGO = {"desde": "2026-12-09", "hasta": "2026-12-10"}


@pytest.fixture
def cliente(sesion):
    aplicacion.dependency_overrides[obtener_sesion] = lambda: sesion
    aplicacion.dependency_overrides[obtener_fuente] = sesion.connection
    try:
        with TestClient(app) as cliente:
            yield cliente
    finally:
        aplicacion.dependency_overrides.pop(obtener_sesion, None)
        aplicacion.dependency_overrides.pop(obtener_fuente, None)


def _ingresar(cliente, sesion, rol="administradora"):
    usuario = sesion.scalar(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Usuario ficticio T23', 'reporte.t23@rumbo.test', 'ficticio', :rol) RETURNING id"
        ),
        {"rol": rol},
    )
    token = crear_token(
        usuario, rol, datetime.now(UTC), timedelta(hours=1), obtener_config().secreto_sesion.get_secret_value()
    )
    cliente.cookies.set(COOKIE, token)
    return usuario


@pytest.mark.parametrize(("rol", "estado"), [(None, 401), ("operador", 403), ("admin_tecnico", 403)])
def test_informe_y_excel_exigen_administradora(cliente, sesion, rol, estado):
    if rol:
        _ingresar(cliente, sesion, rol)
    for ruta in (RUTA, f"{RUTA}/excel"):
        assert cliente.get(ruta, params=RANGO).status_code == estado


def test_consolidado_y_excel_usan_el_mismo_rango_y_preservan_las_columnas(cliente, sesion):
    usuario = _ingresar(cliente, sesion)
    sesion.execute(
        text(
            "INSERT INTO crm.jornada (usuario_id, sede_id, fecha, comentarios_recibidos, observaciones) "
            "SELECT :usuario, id, DATE '2026-12-09', 2, NULL FROM crm.sede WHERE nombre = 'Cochabamba' "
            "UNION ALL SELECT :usuario, id, DATE '2026-12-10', 3, '=1+1' FROM crm.sede WHERE nombre = 'Cochabamba' "
            "UNION ALL SELECT :usuario, id, DATE '2026-12-11', 99, NULL FROM crm.sede WHERE nombre = 'Cochabamba'"
        ),
        {"usuario": usuario},
    )
    sesion.execute(
        text(
            "INSERT INTO crm.usuario_estado_historial (usuario_id, estado, desde) "
            "VALUES (:u, 'disponible', '2026-12-10 12:00Z')"
        ),
        {"u": usuario},
    )
    respuesta = cliente.get(RUTA, params=RANGO)
    assert respuesta.status_code == 200, respuesta.text
    informe = respuesta.json()
    assert [fila["fecha"] for fila in informe["diario"]] == ["2026-12-09", "2026-12-10"]
    assert informe["diario"][1]["hora_inicio"] == "08:00:00"
    for fila in (
        informe["consolidado"]["total"],
        informe["consolidado"]["por_funcionario"][0],
        informe["consolidado"]["por_sede"][0],
    ):
        assert fila["comentarios_recibidos"] == fila["total_recibidos"] == 5
    assert informe["indicadores"][0]["valor"] is None
    assert informe["pendientes"] == []

    descarga = cliente.get(f"{RUTA}/excel", params=RANGO)
    assert descarga.status_code == 200, descarga.text
    assert descarga.headers["content-disposition"] == (
        'attachment; filename="reporte-jornada-2026-12-09-2026-12-10.xlsx"'
    )
    libro = load_workbook(BytesIO(descarga.content))
    try:
        diario = libro["Diario"]
        # El orden fijo es el de RN-82. Las notas potencialmente interpretables son texto literal.
        assert [celda.value for celda in diario[1]][:6] == [
            "Fecha", "Funcionario", "Sede", "Hora inicio", "Hora fin", "Messenger recibidos",
        ]
        assert [celda.value for celda in diario[1]][-2:] == ["Inscripciones verificadas", "Observaciones / incidencias"]
        assert diario["A3"].value.date().isoformat() == "2026-12-10"
        assert diario["D3"].value.isoformat() == "08:00:00"
        assert diario["Z3"].value == "=1+1" and diario["Z3"].data_type == "s"
        encabezados, datos = libro["Consolidado"].values
        consolidado = dict(zip(encabezados, datos, strict=True))
        assert consolidado["Total recibidos"] == 5
        assert libro["Indicadores"]["B2"].number_format == "0.0%"
    finally:
        libro.close()
    assert sesion.scalar(
        text("SELECT detalle FROM crm.auditoria WHERE usuario_id = :u AND accion = 'exportacion.crear'"), {"u": usuario}
    ) == RANGO


def test_valida_rango_y_un_dia_sin_actividad(cliente, sesion):
    _ingresar(cliente, sesion)
    assert cliente.get(RUTA, params={"desde": "2026-12-10", "hasta": "2026-12-09"}).status_code == 422
    assert cliente.get(f"{RUTA}/excel", params={"desde": "mal"}).status_code == 422
    vacio = cliente.get(RUTA, params={"desde": "2000-01-01"}).json()
    assert vacio["hasta"] == vacio["desde"] == "2000-01-01"
    assert vacio["diario"] == [] and vacio["consolidado"]["total"]["inscripciones_verificadas"] == 0


def test_consolidado_y_excel_distinguen_funcionarios_homonimos(cliente, sesion):
    _ingresar(cliente, sesion)
    primero, segundo = sesion.scalars(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Funcionario Ficticio', 'homonimo1.t23@rumbo.test', 'ficticio', 'operador'), "
            "       ('Funcionario Ficticio', 'homonimo2.t23@rumbo.test', 'ficticio', 'operador') RETURNING id"
        )
    ).all()
    sede_id = sesion.scalar(text("SELECT id FROM crm.sede WHERE nombre = 'Cochabamba'"))
    sesion.execute(
        text(
            "INSERT INTO crm.jornada (usuario_id, sede_id, fecha, comentarios_recibidos) VALUES "
            "(:primero, :sede, DATE '2026-12-09', 2), (:primero, :sede, DATE '2026-12-10', 3), "
            "(:segundo, :sede, DATE '2026-12-10', 11)"
        ),
        {"primero": primero, "segundo": segundo, "sede": sede_id},
    )
    respuesta = cliente.get(RUTA, params=RANGO)
    assert respuesta.status_code == 200, respuesta.text
    consolidado = respuesta.json()["consolidado"]
    esperados = {f"Funcionario Ficticio (ID {primero})": 5, f"Funcionario Ficticio (ID {segundo})": 11}
    assert {fila["funcionario"]: fila["total_recibidos"] for fila in consolidado["por_funcionario"]} == esperados
    assert consolidado["total"]["total_recibidos"] == consolidado["por_sede"][0]["total_recibidos"] == 16

    descarga = cliente.get(f"{RUTA}/excel", params=RANGO)
    assert descarga.status_code == 200, descarga.text
    libro = load_workbook(BytesIO(descarga.content), read_only=True)
    try:
        encabezado, *filas = libro["Por funcionario"].values
        assert {fila[0]: fila[encabezado.index("Total recibidos")] for fila in filas} == esperados
    finally:
        libro.close()


def test_inscripciones_siguen_la_medianoche_de_bolivia(cliente, sesion):
    usuario = _ingresar(cliente, sesion)
    lead = sesion.scalar(
        text(
            "WITH nuevo AS (INSERT INTO crm.contacto (nombre) VALUES ('Prospecto ficticio T23') RETURNING id) "
            "INSERT INTO crm.lead (contacto_id, periodo_id, operador_ultimo_id) "
            "SELECT nuevo.id, periodo.id, :u FROM nuevo, crm.periodo WHERE periodo.codigo = '1/2027' RETURNING id"
        ),
        {"u": usuario},
    )
    sesion.execute(
        text(
            "INSERT INTO crm.lead_etapa_historial (lead_id, etapa_anterior, etapa_nueva, origen, creado_en) "
            "VALUES (:lead, 'derivado', 'inscrito', 'sistema', '2026-12-11 03:59:59Z')"
        ),
        {"lead": lead},
    )
    for fecha, esperadas in (("2026-12-10", 1), ("2026-12-11", 0)):
        informe = cliente.get(RUTA, params={"desde": fecha}).json()
        assert informe["consolidado"]["total"]["inscripciones_verificadas"] == esperadas


def test_antiguedad_de_pendiente_sale_como_numero_en_json_y_excel(cliente, sesion):
    _ingresar(cliente, sesion)
    conversacion = sesion.scalar(
        text(
            "WITH c AS (INSERT INTO crm.contacto (nombre) VALUES ('Prospecto ficticio T23') RETURNING id), "
            "l AS (INSERT INTO crm.linea (canal, nombre, externo_id, es_prueba) "
            "VALUES ('messenger', 'Línea ficticia T23', 't23-ficticia', true) RETURNING id) "
            "INSERT INTO crm.conversacion (contacto_id, linea_id) SELECT c.id, l.id FROM c, l RETURNING id"
        )
    )
    sesion.execute(
        text(
            "INSERT INTO crm.mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en) "
            "VALUES (:cv, 'entrante', 'prospecto', 'Prueba pendiente', '2026-12-10 21:30-04')"
        ),
        {"cv": conversacion},
    )
    params = {"desde": "2026-12-10"}
    informe = cliente.get(RUTA, params=params).json()
    assert informe["pendientes"] == [
        {"conversacion_id": conversacion, "funcionario": "Sin asignar", "sede": "Otra", "antiguedad_horas": 2.5}
    ]
    descarga = cliente.get(f"{RUTA}/excel", params=params)
    libro = load_workbook(BytesIO(descarga.content))
    try:
        celda = libro["Pendientes al cierre"]["D2"]
        assert celda.value == 2.5 and celda.data_type == "n"
    finally:
        libro.close()


def test_rol_lector_consulta_reportes_sin_privilegios_sobre_tablas():
    motor = crear_motor(obtener_config())
    if motor is None:
        pytest.skip("requiere DATABASE_URL_REPORTES de Docker")
    try:
        with motor.connect() as conexion:
            assert conexion.scalar(text("SELECT current_user")) == "metabase_lector"
            for vista in ("rpt_jornada", "rpt_jornada_detalle", "rpt_seguimiento_programado", "rpt_jornada_pendiente"):
                assert conexion.scalar(text(f"SELECT count(*) FROM crm.{vista}")) >= 0
            assert conexion.scalar(text("SELECT crm.fn_operador_conversacion_en(-1, now())")) is None
            assert conexion.scalar(text("SELECT crm.fn_operador_contacto_en(-1, now())")) is None
            assert conexion.scalar(text("SELECT has_table_privilege('crm.contacto', 'SELECT')")) is False
            assert conexion.scalar(text("SELECT has_table_privilege('crm.jornada', 'INSERT')")) is False
    finally:
        motor.dispose()
