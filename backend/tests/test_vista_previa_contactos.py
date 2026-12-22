"""Primer recorrido de P09 en PostgreSQL, con archivos y usuarios ficticios."""

from base64 import b64encode
from csv import reader
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from io import BytesIO, StringIO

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
CONFIRMAR = "/importaciones/contactos/confirmar"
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


def _entrar(cliente, sesion, rol, sufijo=""):
    uid = sesion.scalar(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Prueba Ficticia', :correo, 'hash-ficticio', :rol) RETURNING id"
        ),
        {"correo": f"{rol}.t10{sufijo}@rumbo.test", "rol": rol},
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
        (6, "sede", "desconocida"),
    ]
    opciones = previa["opciones"]["unidad_educativa"]
    assert [opcion["contexto"] for opcion in opciones] == ["Localidad A", "Localidad B"]
    assert previa["revisiones"][0]["candidatos"] == [opcion["id"] for opcion in opciones]
    assert previa["revisiones"][1]["candidatos"] is None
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
    sede = _sede(sesion, "Cochabamba")
    confirmacion = cliente.post(
        CONFIRMAR,
        json={
            "archivo": b64encode(archivo.getvalue()).decode(),
            "huella": previa["huella"],
            "nombre_archivo": "base-t10.xlsx",
            "formato": "xlsx",
            "hoja": previa["hoja"],
            "fila_encabezado": 2,
            "mapeo": {2: "nombre", 3: "telefono", 4: "nombre"},
            "periodo_id": sesion.scalar(text("SELECT id FROM crm.periodo WHERE codigo = '1/2027'")),
            "campania_nueva": "Campaña Excel Ficticia",
            "etiqueta": "Base: Excel Ficticio",
            "sede_id": sede,
            "responsable": "Responsable Ficticio",
        },
    )
    assert confirmacion.status_code == 200, confirmacion.text
    assert confirmacion.json()["nuevas"] == 1
    assert sesion.execute(
        text("SELECT sede_id, responsable, hoja FROM crm.importacion WHERE id = :id"),
        {"id": confirmacion.json()["id"]},
    ).one() == (sede, "Responsable Ficticio", "Base ficticia")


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


def _confirmacion(cliente, sesion, archivo, **opciones):
    respuesta = cliente.post(RUTA, params={"formato": "csv"}, content=archivo)
    assert respuesta.status_code == 200, respuesta.text
    vista = respuesta.json()
    return {
        "archivo": b64encode(archivo).decode(),
        "huella": vista["huella"],
        "nombre_archivo": "prueba-t10.csv",
        "formato": "csv",
        "fila_encabezado": vista["fila_encabezado"],
        "mapeo": {col["numero"]: col["campo"] for col in vista["columnas"] if col["campo"]},
        "periodo_id": sesion.scalar(text("SELECT id FROM crm.periodo WHERE codigo = '1/2027'")),
        "campania_nueva": "Campaña Ficticia T10",
        "etiqueta": "Base: Prueba T10",
        **opciones,
    }


def _sede(sesion, nombre):
    return sesion.execute(text("SELECT id FROM crm.sede WHERE nombre = :nombre"), {"nombre": nombre}).scalar_one()


def test_confirma_contactos_y_alias_sin_reemplazar_datos_y_exporta_errores(cliente, sesion):
    autor = _entrar(cliente, sesion, "administradora")
    contacto = sesion.scalar(
        text(
            "INSERT INTO crm.contacto (nombre, telefono_e164, email) "
            "VALUES ('Nombre Ficticio Confirmado', '+59170001001', 'confirmado@rumbo.test') RETURNING id"
        )
    )
    sesion.execute(
        text(
            "INSERT INTO crm.contacto_identidad (contacto_id, canal, externo_id, nombre_perfil) "
            "VALUES (:id, 'whatsapp', 'bsuid-ficticio-t10', 'Perfil Guardado')"
        ),
        {"id": contacto},
    )
    carrera = sesion.scalar(text("SELECT id FROM crm.carrera WHERE nombre = 'Medicina'"))
    sede_confirmada = _sede(sesion, "Cobija")
    sede_alias = _sede(sesion, "Cochabamba")
    sesion.execute(
        text(
            "INSERT INTO crm.lead (contacto_id, periodo_id, sede_id, carrera_id, canal_origen) "
            "SELECT :contacto, id, :sede, :carrera, 'whatsapp' FROM crm.periodo WHERE codigo = '1/2027'"
        ),
        {"contacto": contacto, "sede": sede_confirmada, "carrera": carrera},
    )
    archivo = (
        "Nombre;Teléfono;Correo;Localidad;Sede;Carrera;Sin WhatsApp;Nombre de perfil;Historial\n"
        "Nombre de origen;70001001;archivo@rumbo.test;Ciudad Ficticia;Campus Florida;"
        "Ingeniería de Sistemas;Número equivocado;Perfil de planilla;Texto de seguimiento\n"
        "Duplicada ficticia;70001001;otro@rumbo.test;;;;;;\n"
        "Contacto ficticio;70001002;;;Sede Ficticia T10;;No;Perfil sin identidad;\n"
        "=CELDA_FICTICIA;sin teléfono;;;;;;Perfil ficticio;\n"
        "Teléfono pendiente;24000000;;;;;;;\n"
    ).encode()
    datos = _confirmacion(
        cliente, sesion, archivo, decisiones=[{"fila": 4, "tipo": "sede", "ref_id": sede_alias, "guardar_alias": True}]
    )
    r = cliente.post(CONFIRMAR, json=datos)
    assert r.status_code == 200, r.text
    resumen = r.json()
    assert resumen == {
        "id": resumen["id"],
        "filas_total": 5,
        "nuevas": 1,
        "actualizadas": 1,
        "sin_cambios": 0,
        "duplicadas": 1,
        "errores": 2,
    }
    assert cliente.post(CONFIRMAR, json=datos).json() == resumen
    assert sesion.scalar(text("SELECT count(*) FROM crm.importacion WHERE creado_por = :id"), {"id": autor}) == 1
    assert sesion.execute(
        text(
            "SELECT nombre, email, localidad, sin_whatsapp, consentimiento_marketing FROM crm.contacto WHERE id = :id"
        ),
        {"id": contacto},
    ).one() == ("Nombre Ficticio Confirmado", "confirmado@rumbo.test", "Ciudad Ficticia", True, False)
    assert sesion.execute(
        text("SELECT sede_id, carrera_id, canal_origen FROM crm.lead WHERE contacto_id = :id"),
        {"id": contacto},
    ).one() == (sede_confirmada, carrera, "whatsapp")
    assert (
        sesion.scalar(
            text("SELECT nombre_perfil FROM crm.contacto_identidad WHERE contacto_id = :id"), {"id": contacto}
        )
        == "Perfil Guardado"
    )
    assert (
        sesion.scalar(text("SELECT count(*) FROM crm.contacto_etiqueta WHERE contacto_id = :id"), {"id": contacto}) == 1
    )
    assert sesion.execute(
        text(
            "SELECT ref_id, creado_por FROM crm.alias_catalogo "
            "WHERE tipo = 'sede' AND texto_normalizado = 'sede ficticia t10'"
        )
    ).one() == (sede_alias, autor)
    assert sesion.scalar(text("SELECT count(*) FROM crm.contacto WHERE telefono_e164 = '+59170001002'")) == 1
    assert sesion.scalar(text("SELECT count(*) FROM crm.contacto WHERE telefono_e164 = '+59124000000'")) == 0
    ruta_errores = f"/importaciones/contactos/{resumen['id']}/errores"
    descarga = cliente.get(ruta_errores)
    assert descarga.status_code == 200
    assert "attachment" in descarga.headers["content-disposition"]
    filas = list(reader(StringIO(descarga.content.decode("utf-8-sig")), delimiter=";"))
    assert filas[0][:3] == ["Fila", "Estado del teléfono", "Motivo"]
    assert filas[1][0] == "5" and filas[1][3] == "'=CELDA_FICTICIA"
    assert filas[2][:2] == ["6", "probable"]
    _entrar(cliente, sesion, "administradora", ".otra")
    assert cliente.get(ruta_errores).status_code == 404
    _entrar(cliente, sesion, "operador")
    assert cliente.post(CONFIRMAR, json=datos).status_code == 403
    assert cliente.get(ruta_errores).status_code == 403


def test_confirma_probable_y_recuerda_mapeo_sin_crear_identidad(cliente, sesion):
    _entrar(cliente, sesion, "administradora")
    archivo = b"Nombre;Telefono;Dato de origen\nPrueba Ficticia;24000000;Nombre WhatsApp\n"
    datos = _confirmacion(
        cliente, sesion, archivo, mapeo={1: "nombre", 2: "telefono", 3: "perfil"}, telefonos_confirmados=[2]
    )
    r = cliente.post(CONFIRMAR, json=datos)
    assert r.status_code == 200, r.text
    assert r.json()["nuevas"] == 1
    assert r.json()["errores"] == 0
    contacto_id = sesion.scalar(text("SELECT id FROM crm.contacto WHERE telefono_e164 = '+59124000000'"))
    assert (
        sesion.scalar(text("SELECT count(*) FROM crm.contacto_identidad WHERE contacto_id = :id"), {"id": contacto_id})
        == 0
    )
    previa = cliente.post(RUTA, params={"formato": "csv"}, content=archivo).json()
    assert previa["columnas"][2]["campo"] == "perfil"
    assert previa["muestra"][0]["estado"] == "revision_telefono"


def test_telefono_de_un_contacto_fusionado_apunta_al_contacto_vigente(cliente, sesion):
    _entrar(cliente, sesion, "administradora")
    vigente = sesion.scalar(text("INSERT INTO crm.contacto (nombre) VALUES ('Nombre Ficticio Vigente') RETURNING id"))
    sesion.execute(
        text("INSERT INTO crm.contacto (telefono_e164, fusionado_en_id) VALUES ('+59170001001', :vigente)"),
        {"vigente": vigente},
    )
    archivo = b"Nombre;Telefono;Correo\nNombre del archivo;70001001;ficticio.vigente@rumbo.test\n"
    resultado = cliente.post(CONFIRMAR, json=_confirmacion(cliente, sesion, archivo))
    assert resultado.status_code == 200, resultado.text
    assert resultado.json()["nuevas"] == 0
    assert resultado.json()["actualizadas"] == 1
    assert sesion.execute(text("SELECT nombre, email FROM crm.contacto WHERE id = :id"), {"id": vigente}).one() == (
        "Nombre Ficticio Vigente",
        "ficticio.vigente@rumbo.test",
    )
    assert (
        sesion.scalar(
            text("SELECT contacto_id FROM crm.importacion_fila WHERE importacion_id = :id"),
            {"id": resultado.json()["id"]},
        )
        == vigente
    )


def test_conflicto_de_alias_o_fallo_en_configuracion_deshace_la_importacion(cliente, sesion):
    _entrar(cliente, sesion, "administradora")
    archivo = (
        b"Nombre;Telefono;Sede\nPrueba Uno;70001001;Sede de Prueba Unificada\n"
        b"Prueba Dos;70001002;Sede de Prueba Unificada\n"
    )
    sede = _sede(sesion, "Cochabamba")
    datos = _confirmacion(
        cliente,
        sesion,
        archivo,
        decisiones=[
            {"fila": 2, "tipo": "sede", "ref_id": sede, "guardar_alias": True},
            {"fila": 3, "tipo": "sede", "ref_id": _sede(sesion, "Cobija")},
        ],
    )
    sesion.commit()
    assert cliente.post(CONFIRMAR, json=datos).status_code == 409
    datos["decisiones"][1]["ref_id"] = sede
    datos["periodo_id"] = 30_000
    assert cliente.post(CONFIRMAR, json=datos).status_code == 422
    assert (
        sesion.scalar(
            text(
                "SELECT count(*) FROM crm.alias_catalogo WHERE tipo = 'sede' "
                "AND texto_normalizado = 'sede de prueba unificada'"
            )
        )
        == 0
    )
    assert sesion.scalar(text("SELECT count(*) FROM crm.contacto WHERE telefono_e164 = '+59170001001'")) == 0
    assert sesion.scalar(text("SELECT count(*) FROM crm.importacion WHERE nombre_archivo = 'prueba-t10.csv'")) == 0


def test_confirmacion_valida_el_archivo_y_exige_resolver_homonimos(cliente, sesion):
    _entrar(cliente, sesion, "administradora")
    opciones = sesion.scalars(
        text(
            "INSERT INTO crm.unidad_educativa (nombre, localidad) "
            "VALUES ('Colegio Ficticio', 'A'), ('Colegio Ficticio', 'B') RETURNING id"
        )
    ).all()
    archivo = b"Nombre;Telefono;Colegio\nPrueba Ficticia;70001001;Colegio Ficticio\n"
    datos = _confirmacion(cliente, sesion, archivo)
    sesion.commit()
    assert cliente.post(CONFIRMAR, json={**datos, "huella": sha256(b"otro archivo").hexdigest()}).status_code == 422
    assert cliente.post(CONFIRMAR, json=datos).status_code == 422
    datos["decisiones"] = [{"fila": 2, "tipo": "unidad_educativa", "ref_id": opciones[0], "guardar_alias": True}]
    assert cliente.post(CONFIRMAR, json=datos).status_code == 409
    datos["decisiones"][0]["guardar_alias"] = False
    r = cliente.post(CONFIRMAR, json=datos)
    assert r.status_code == 200, r.text
    assert (
        sesion.scalar(text("SELECT unidad_educativa_id FROM crm.contacto WHERE telefono_e164 = '+59170001001'"))
        == opciones[0]
    )
    assert (
        sesion.scalar(
            text(
                "SELECT count(*) FROM crm.alias_catalogo WHERE tipo = 'unidad_educativa' "
                "AND texto_normalizado = 'colegio ficticio'"
            )
        )
        == 0
    )
