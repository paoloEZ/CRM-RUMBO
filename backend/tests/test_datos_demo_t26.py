"""Recorrido de los tres Excel de la demo por P09 y P10."""

from base64 import b64encode
from csv import DictReader
from datetime import UTC, datetime, timedelta
from io import BytesIO, StringIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import text

from app.main import aplicacion, app
from app.modulos.reportes.api import obtener_fuente
from app.nucleo.autenticacion import COOKIE
from app.nucleo.bd import obtener_sesion
from app.nucleo.config import obtener_config
from app.nucleo.tokens import crear_token
from scripts.preparar_t26 import PERIODO, ZONA, preparar

ARCHIVOS = Path(__file__).parent / "fixtures" / "t26"
CONTACTOS = "/importaciones/contactos"
INSCRITOS = "/importaciones/inscritos/confirmar"
JORNADA = "/reportes/jornada"


def _json(respuesta):
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _contactos(cliente, archivo, periodo, pais, campania, sede_valle=None):
    contenido = (ARCHIVOS / archivo).read_bytes()
    previa = _json(
        cliente.post(f"{CONTACTOS}/vista-previa", params={"formato": "xlsx", "pais": pais}, content=contenido)
    )
    assert previa["fila_encabezado"] == 2
    decisiones = []
    if sede_valle is not None:
        assert [(fila["tipo"], fila["valor"]) for fila in previa["revisiones"]] == [("sede", "Sede Demo Valle")]
        revision = previa["revisiones"][0]
        decisiones.append({"fila": revision["fila"], "tipo": "sede", "ref_id": sede_valle, "guardar_alias": True})
    resultado = _json(
        cliente.post(
            f"{CONTACTOS}/confirmar",
            json={
                "archivo": b64encode(contenido).decode(),
                "huella": previa["huella"],
                "nombre_archivo": archivo,
                "formato": "xlsx",
                "pais": pais,
                "hoja": previa["hoja"],
                "fila_encabezado": previa["fila_encabezado"],
                "mapeo": {
                    str(columna["numero"]): columna["campo"] for columna in previa["columnas"] if columna["campo"]
                },
                "periodo_id": periodo,
                "campania_nueva": campania,
                "etiqueta": campania,
                "decisiones": decisiones,
            },
        )
    )
    return previa, resultado


def verificar_recorrido(cliente, preparar_escenario):
    """Permite ejecutar las mismas comprobaciones contra TestClient o el HTTP del contenedor."""
    catalogos = _json(cliente.get(f"{CONTACTOS}/configuracion"))
    periodo = next(item["id"] for item in catalogos["periodos"] if item["nombre"] == PERIODO)
    valle = next(item["id"] for item in catalogos["sedes"] if item["nombre"] == "Cochabamba")

    _, primera = _contactos(cliente, "01-contactos-preuniversitario.xlsx", periodo, "BO", "T26 Preuniversitario", valle)
    assert (primera["nuevas"], primera["errores"]) == (3, 1)
    errores = cliente.get(f"{CONTACTOS}/{primera['id']}/errores")
    assert errores.status_code == 200
    fila_error, = DictReader(StringIO(errores.content.decode("utf-8-sig")), delimiter=";")
    assert fila_error["Fila"] == "6" and fila_error["Teléfono / WhatsApp"] == "000"

    previa, segunda = _contactos(cliente, "02-contactos-colegio.xlsx", periodo, "BR", "T26 Colegio")
    assert previa["conteo"] == {"nueva": 2, "existente": 1}
    assert [columna["campo"] for columna in previa["columnas"] if columna["nombre"] == "Fecha"] == [None, None]
    assert (segunda["nuevas"], segunda["errores"]) == (2, 0)

    anterior, hoy = preparar_escenario()
    archivo = "03-inscritos-plataforma.xlsx"
    params = {"formato": "xlsx", "periodo_id": periodo, "nombre_archivo": archivo}
    contenido = (ARCHIVOS / archivo).read_bytes()
    cruce = _json(cliente.post(INSCRITOS, params=params, content=contenido))
    assert cruce["por_metodo"] == {"telefono": 2, "nombre_fecha_nacimiento": 1}
    assert (cruce["leads_inscritos"], cruce["revision"], cruce["fechas_dudosas"]) == (3, 1, 1)
    assert [(fila["fila"], fila["estado"]) for fila in cruce["detalle"]] == [(11, "revision")]

    reimportacion = _json(cliente.post(INSCRITOS, params=params, content=contenido))
    assert reimportacion["nuevos"] == reimportacion["leads_inscritos"] == 0
    diario = _json(cliente.get(JORNADA, params={"desde": hoy.isoformat()}))
    totales_sede = {fila["sede"]: fila["inscripciones_verificadas"] for fila in diario["consolidado"]["por_sede"]}
    assert totales_sede == {"Cochabamba": 2, "Ivirgarzama": 1}

    rango = {"desde": anterior.isoformat(), "hasta": hoy.isoformat()}
    total = _json(cliente.get(JORNADA, params=rango))["consolidado"]["total"]
    assert (total["inscripciones_verificadas"], total["total_recibidos"]) == (3, 10)
    descarga = cliente.get(f"{JORNADA}/excel", params=rango)
    assert descarga.status_code == 200, descarga.text
    libro = load_workbook(BytesIO(descarga.content), read_only=True)
    try:
        assert libro.sheetnames == [
            "Diario", "Consolidado", "Por funcionario", "Por sede", "Indicadores", "Pendientes al cierre",
        ]
        encabezados, valores = libro["Consolidado"].values
        celdas = dict(zip(encabezados, valores, strict=True))
        assert (celdas["Inscripciones verificadas"], celdas["Total recibidos"]) == (3, 10)
    finally:
        libro.close()


def test_las_tres_planillas_ficticias_funcionan_de_p09_a_p10(sesion):
    admin = sesion.scalar(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Administradora Ficticia T26', 'administradora.t26@rumbo.test', 'ficticio', 'administradora') "
            "RETURNING id"
        )
    )
    sesion.execute(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) VALUES "
            "('Funcionario 1', 'funcionario1@rumbo.test', 'ficticio', 'operador'), "
            "('Funcionario 2', 'funcionario2@rumbo.test', 'ficticio', 'operador') ON CONFLICT (email) DO NOTHING"
        )
    )

    def preparar_escenario():
        hoy = datetime.now(ZONA).date()
        anterior = preparar(sesion, hoy)
        assert preparar(sesion, hoy) == anterior
        return anterior, hoy

    aplicacion.dependency_overrides[obtener_sesion] = lambda: sesion
    aplicacion.dependency_overrides[obtener_fuente] = sesion.connection
    try:
        with TestClient(app) as cliente:
            token = crear_token(
                admin, "administradora", datetime.now(UTC), timedelta(hours=1),
                obtener_config().secreto_sesion.get_secret_value(),
            )
            cliente.cookies.set(COOKIE, token)
            verificar_recorrido(cliente, preparar_escenario)
    finally:
        aplicacion.dependency_overrides.pop(obtener_sesion, None)
        aplicacion.dependency_overrides.pop(obtener_fuente, None)

    contactos = sesion.execute(
        text("SELECT nombre, sin_whatsapp FROM crm.contacto WHERE telefono_e164 IN ('+59170002601', '+5568900002626')")
    ).all()
    assert dict(contactos) == {"Alba Ficticia T26": False, "Clara Ficticia T26": True}
