"""Cruce con PostgreSQL, historial de T-20 y reporte de jornada."""

from csv import reader
from datetime import UTC, datetime, timedelta
from io import BytesIO, StringIO
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import text

from app.main import aplicacion, app
from app.modulos.importaciones import persistir_inscritos
from app.modulos.leads.etapas import TransicionInvalida
from app.modulos.reportes.jornada import consultar
from app.nucleo.autenticacion import COOKIE
from app.nucleo.bd import obtener_sesion
from app.nucleo.config import obtener_config
from app.nucleo.tokens import crear_token

RUTA = "/importaciones/inscritos/confirmar"


@pytest.fixture
def cliente(sesion):
    aplicacion.dependency_overrides[obtener_sesion] = lambda: sesion
    try:
        with TestClient(app) as conexion:
            yield conexion
    finally:
        aplicacion.dependency_overrides.pop(obtener_sesion, None)


def _usuario(sesion, rol, nombre):
    return sesion.scalar(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) "
            "VALUES (:nombre, :correo, 'hash-ficticio', :rol) RETURNING id"
        ),
        {"nombre": nombre, "correo": f"{rol}.prueba.t11@rumbo.test", "rol": rol},
    )


def _sesion(cliente, usuario, rol):
    token = crear_token(
        usuario,
        rol,
        datetime.now(UTC),
        timedelta(hours=12),
        obtener_config().secreto_sesion.get_secret_value(),
    )
    cliente.cookies.set(COOKIE, token)


def _periodo(sesion):
    return sesion.scalar(text("SELECT id FROM crm.periodo WHERE codigo = '1/2027'"))


def _contacto(sesion, nombre, telefono=None, ci=None, nacimiento=None):
    return sesion.scalar(
        text(
            "INSERT INTO crm.contacto (nombre, telefono_e164, ci, fecha_nacimiento) "
            "VALUES (:nombre, :telefono, :ci, CAST(:nacimiento AS date)) RETURNING id"
        ),
        {"nombre": nombre, "telefono": telefono, "ci": ci, "nacimiento": nacimiento},
    )


def _lead(sesion, contacto, periodo, operador=None):
    return sesion.scalar(
        text(
            "INSERT INTO crm.lead (contacto_id, periodo_id, operador_ultimo_id) "
            "VALUES (:contacto, :periodo, :operador) RETURNING id"
        ),
        {"contacto": contacto, "periodo": periodo, "operador": operador},
    )


def _subir(cliente, periodo, contenido, formato="csv"):
    datos = contenido.encode() if isinstance(contenido, str) else contenido
    return cliente.post(
        RUTA,
        params={"formato": formato, "periodo_id": periodo, "nombre_archivo": f"prueba-inscritos.{formato}"},
        content=datos,
    )


@pytest.mark.parametrize(("rol", "estado"), [(None, 401), ("operador", 403), ("admin_tecnico", 403)])
def test_restringe_el_cruce_a_administradoras(cliente, sesion, rol, estado):
    if rol is not None:
        _sesion(cliente, _usuario(sesion, rol, "Persona Ficticia T11"), rol)
    r = _subir(cliente, _periodo(sesion), "Nombre;Celular\nPrueba Ficticia;70001201")
    assert r.status_code == estado
    assert sesion.scalar(text("SELECT count(*) FROM crm.importacion WHERE tipo = 'inscritos'")) == 0


def test_cruza_los_tres_metodos_y_rpt_jornada_recibe_un_evento_por_lead(cliente, sesion):
    periodo = _periodo(sesion)
    admin = _usuario(sesion, "administradora", "Administradora Ficticia T11")
    operador = _usuario(sesion, "operador", "Operador Ficticio T11")
    _sesion(cliente, admin, "administradora")
    por_ci = _contacto(sesion, "Nombre Ficticio Confirmado", ci="FICT-T11-A")
    por_telefono = _contacto(sesion, "Prueba Dos", "+59170001202")
    por_nombre = _contacto(sesion, "Prueba Trés", nacimiento="2001-12-15")
    _contacto(sesion, "Prueba Probable", "+59124001204")
    _contacto(sesion, "Prueba Homónima", nacimiento="2002-12-15")
    _contacto(sesion, "Prueba Homonima", nacimiento="2002-12-15")
    for contacto in (por_ci, por_telefono, por_nombre):
        _lead(sesion, contacto, periodo, operador)
    sede = sesion.scalar(text("SELECT id FROM crm.sede WHERE nombre = 'Cochabamba'"))
    colegio = sesion.scalar(
        text("INSERT INTO crm.unidad_educativa (nombre) VALUES ('Colegio Ficticio T11') RETURNING id")
    )
    sesion.execute(text("UPDATE crm.contacto SET localidad = 'Localidad Confirmada' WHERE id = :id"), {"id": por_ci})
    archivo = (
        "Nombre;CI;Celular;Fecha de Nacimiento;Fecha Inscripción;Colegio/Lugar;Sede\n"
        "Nombre Ficticio Archivo;fict-t11-a;70001202;15/12/2000;20/12/2026;"
        "Colegio Ficticio T11 - Localidad Archivo;Campus Florida\n"
        "Prueba Dos;;70001202;;20/12/2026;;\n"
        "Prueba Tres;;;15/12/2001;30/11/20026;;\n"
        "Prueba Probable;;24001204;;;;\n"
        "Prueba Homonima;;;15/12/2002;20/12/2026;;\n"
        ";;70001205;;;;\n"
    )
    r = _subir(cliente, periodo, archivo)
    assert r.status_code == 200, r.text
    resultado = r.json()
    assert resultado["por_metodo"] == {"ci": 1, "telefono": 1, "nombre_fecha_nacimiento": 1}
    assert [resultado[campo] for campo in ("filas_total", "nuevos", "revision", "sin_coincidencia", "errores")] == [
        6,
        5,
        1,
        1,
        1,
    ]
    assert resultado["leads_inscritos"] == 3 and resultado["fechas_dudosas"] == 1
    assert [fila["fila"] for fila in resultado["detalle"]] == [4, 5, 6, 7]
    assert sesion.execute(
        text("SELECT nombre, localidad, unidad_educativa_id FROM crm.contacto WHERE id = :id"),
        {"id": por_ci},
    ).one() == ("Nombre Ficticio Confirmado", "Localidad Confirmada", colegio)
    assert sesion.execute(
        text(
            "SELECT fecha_inscripcion, fecha_inscripcion_original, fecha_dudosa "
            "FROM crm.inscrito WHERE contacto_id = :id"
        ),
        {"id": por_nombre},
    ).one() == (None, "30/11/20026", True)
    assert sesion.scalar(text("SELECT sede_id FROM crm.inscrito WHERE contacto_id = :id"), {"id": por_ci}) == sede
    historial = sesion.execute(
        text(
            "SELECT l.contacto_id, h.origen, h.usuario_id FROM crm.lead l "
            "JOIN crm.lead_etapa_historial h ON h.lead_id = l.id "
            "JOIN crm.inscrito i ON i.id = l.inscrito_id AND i.contacto_id = l.contacto_id "
            "WHERE l.etapa = 'inscrito' AND h.etapa_nueva = 'inscrito' ORDER BY l.contacto_id"
        ),
    ).all()
    assert historial == [(por_ci, "sistema", admin), (por_telefono, "sistema", admin), (por_nombre, "sistema", admin)]

    libro = Workbook()
    for fila in reader(StringIO(archivo), delimiter=";"):
        libro.active.append(fila)
    excel = BytesIO()
    libro.save(excel)
    libro.close()
    r = _subir(cliente, periodo, excel.getvalue(), "xlsx")
    assert r.status_code == 200, r.text
    assert r.json()["nuevos"] == r.json()["leads_inscritos"] == 0
    assert sesion.scalar(text("SELECT count(*) FROM crm.inscrito WHERE periodo_id = :id"), {"id": periodo}) == 5
    assert (
        sesion.scalar(
            text(
                "SELECT sum(inscripciones_verificadas) FROM crm.rpt_jornada WHERE funcionario = 'Operador Ficticio T11'"
            )
        )
        == 3
    )
    fecha_bo = sesion.scalar(text("SELECT now()")).astimezone(ZoneInfo("America/La_Paz")).date()
    informe = consultar(sesion.connection(), fecha_bo, fecha_bo)
    operador_t11 = next(
        fila for fila in informe["consolidado"]["por_funcionario"] if fila["funcionario"] == "Operador Ficticio T11"
    )
    assert operador_t11["inscripciones_verificadas"] == 3


def test_jornada_cuenta_dos_leads_del_mismo_contacto_en_distintos_periodos(cliente, sesion):
    admin = _usuario(sesion, "administradora", "Administradora Ficticia T23")
    operador = _usuario(sesion, "operador", "Operador Ficticio T23")
    _sesion(cliente, admin, "administradora")
    otro_periodo = sesion.scalar(
        text(
            "INSERT INTO crm.periodo (codigo, captacion_desde, captacion_hasta) "
            "VALUES ('2/2099', '2099-06-01', '2099-09-01') RETURNING id"
        )
    )
    contacto = _contacto(sesion, "Prospecto Ficticio T23", ci="FICT-T23-DOS")
    archivo = "Nombre;CI\nProspecto Ficticio T23;FICT-T23-DOS"
    for periodo in (_periodo(sesion), otro_periodo):
        _lead(sesion, contacto, periodo, operador)
        primera = _subir(cliente, periodo, archivo)
        assert primera.status_code == 200, primera.text
        assert primera.json()["leads_inscritos"] == 1
        reimportacion = _subir(cliente, periodo, archivo)
        assert reimportacion.status_code == 200, reimportacion.text
        assert reimportacion.json()["leads_inscritos"] == 0

    fecha_bo = sesion.scalar(text("SELECT now()")).astimezone(ZoneInfo("America/La_Paz")).date()
    assert sesion.scalar(
        text(
            "SELECT inscripciones_verificadas FROM crm.rpt_jornada "
            "WHERE fecha = :fecha AND funcionario = 'Operador Ficticio T23' AND sede = 'Otra'"
        ),
        {"fecha": fecha_bo},
    ) == 2
    informe = consultar(sesion.connection(), fecha_bo, fecha_bo)
    assert informe["consolidado"]["total"]["inscripciones_verificadas"] == 2


def test_reimporta_con_ci_corrige_la_fila_y_protege_el_vinculo_del_lead(cliente, sesion):
    periodo = _periodo(sesion)
    _sesion(cliente, _usuario(sesion, "administradora", "Administradora Ficticia T11"), "administradora")
    contacto = _contacto(sesion, "Prueba Ficticia", "+59170001209")
    lead = _lead(sesion, contacto, periodo)
    primero = _subir(cliente, periodo, "Nombre;Celular;Tipo de Beca\nPrueba Ficticia;70001209;Beca Original")
    assert primero.status_code == 200, primero.text
    corregido = (
        "Nombre;CI;Celular;Tipo de Beca\n"
        "Prueba Ficticia;FICT-T11-C;70001209;Beca Corregida\n"
        "Prueba Ficticia;FICT-T11-C;70001209;Beca Corregida\n"
        "Otra Persona Ficticia;;70001209;Beca Ficticia"
    )
    r = _subir(cliente, periodo, corregido)
    assert r.status_code == 200, r.text
    assert r.json()["actualizados"] == r.json()["duplicados"] == r.json()["revision"] == 1
    assert r.json()["leads_inscritos"] == 0
    assert sesion.execute(
        text(
            "SELECT i.ci, i.tipo_beca, c.ci FROM crm.lead l JOIN crm.inscrito i ON i.id = l.inscrito_id "
            "JOIN crm.contacto c ON c.id = l.contacto_id WHERE l.id = :id"
        ),
        {"id": lead},
    ).one() == ("FICT-T11-C", "Beca Corregida", "FICT-T11-C")
    assert sesion.scalar(text("SELECT count(*) FROM crm.lead_etapa_historial WHERE lead_id = :id"), {"id": lead}) == 1


def test_fallo_de_transicion_revierte_el_lote_y_los_contactos(cliente, sesion, monkeypatch):
    periodo = _periodo(sesion)
    _sesion(cliente, _usuario(sesion, "administradora", "Administradora Ficticia T11"), "administradora")
    contacto = _contacto(sesion, "Prueba Ficticia", "+59170001210")
    lead = _lead(sesion, contacto, periodo)
    sesion.commit()

    def fallar(*args, **kwargs):
        raise TransicionInvalida("Fallo ficticio en el contrato de T-20")

    monkeypatch.setattr(persistir_inscritos, "cambiar_etapa", fallar)
    r = _subir(cliente, periodo, "Nombre;CI;Celular\nPrueba Ficticia;FICT-REVERSION;70001210")
    assert r.status_code == 409
    assert sesion.scalar(text("SELECT count(*) FROM crm.inscrito")) == 0
    assert sesion.scalar(text("SELECT count(*) FROM crm.importacion WHERE tipo = 'inscritos'")) == 0
    assert sesion.scalar(text("SELECT ci FROM crm.contacto WHERE id = :id"), {"id": contacto}) is None
    assert sesion.scalar(text("SELECT etapa FROM crm.lead WHERE id = :id"), {"id": lead}) == "nuevo"


def test_solo_avanza_el_lead_del_periodo_y_un_ci_distinto_requiere_revision(cliente, sesion):
    _sesion(cliente, _usuario(sesion, "administradora", "Administradora Ficticia T11"), "administradora")
    periodo = _periodo(sesion)
    anterior = sesion.scalar(
        text(
            "INSERT INTO crm.periodo (codigo, captacion_desde, captacion_hasta) "
            "VALUES ('2/2026', '2026-03-01', '2026-08-31') RETURNING id"
        )
    )
    contacto = _contacto(sesion, "Prueba de otro periodo", "+59170001251")
    otro = _contacto(sesion, "Prueba de CI distinto", "+59170001252", ci="FICT-CI-CONFIRMADO")
    lead_anterior = _lead(sesion, contacto, anterior)
    lead_actual = _lead(sesion, otro, periodo)
    r = _subir(
        cliente,
        periodo,
        "Nombre;CI;Celular\nPrueba de otro periodo;;70001251\nPrueba de CI distinto;FICT-CI-INFORME;70001252",
    )
    assert r.status_code == 200, r.text
    assert r.json()["leads_inscritos"] == 0 and r.json()["revision"] == 1
    assert r.json()["detalle"][0]["motivos"] == ["El contacto no tiene un lead en el periodo elegido."]
    assert sesion.scalars(
        text("SELECT etapa FROM crm.lead WHERE id = ANY(:ids) ORDER BY id"),
        {"ids": [lead_anterior, lead_actual]},
    ).all() == ["nuevo", "nuevo"]


def test_reimportacion_con_ci_de_otra_persona_conserva_vinculo_y_no_confirma_lead(cliente, sesion):
    periodo = _periodo(sesion)
    admin = _usuario(sesion, "administradora", "Administradora Ficticia T11")
    operador = _usuario(sesion, "operador", "Operador Ficticio T11")
    _sesion(cliente, admin, "administradora")
    vinculado = _contacto(sesion, "Prueba Ficticia Vinculada", "+59170001261")
    original = "Nombre;Celular;Localidad\nPrueba Ficticia Vinculada;70001261;Localidad Original"
    primero = _subir(cliente, periodo, original)
    assert primero.status_code == 200, primero.text
    assert primero.json()["automaticos"] == 1 and primero.json()["leads_inscritos"] == 0
    lead = _lead(sesion, vinculado, periodo, operador)
    otro = _contacto(sesion, "Prueba Ficticia Titular", ci="FICT-T11-OTRO")

    contradictorio = (
        "Nombre;Celular;CI;Localidad;Fecha de Nacimiento\n"
        "Prueba Ficticia Vinculada;70001261;FICT-T11-OTRO;Localidad Nueva;15/12/2001"
    )
    r = _subir(cliente, periodo, contradictorio)
    assert r.status_code == 200, r.text
    resultado = r.json()
    assert resultado["revision"] == resultado["sin_cambios"] == 1
    assert resultado["automaticos"] == resultado["actualizados"] == resultado["leads_inscritos"] == 0
    assert "contradice el vínculo confirmado" in resultado["detalle"][0]["motivos"][0]
    assert sesion.execute(text("SELECT contacto_id, ci, localidad, estado_cruce FROM crm.inscrito")).one() == (
        vinculado,
        None,
        "Localidad Original",
        "automatico",
    )
    assert sesion.execute(
        text("SELECT ci, localidad, fecha_nacimiento FROM crm.contacto WHERE id = :id"),
        {"id": vinculado},
    ).one() == (None, "Localidad Original", None)
    assert sesion.scalar(text("SELECT ci FROM crm.contacto WHERE id = :id"), {"id": otro}) == "FICT-T11-OTRO"
    assert sesion.execute(
        text("SELECT etapa, inscrito_id FROM crm.lead WHERE id = :id"),
        {"id": lead},
    ).one() == ("nuevo", None)
    assert sesion.scalar(text("SELECT count(*) FROM crm.lead_etapa_historial WHERE lead_id = :id"), {"id": lead}) == 0
    assert (
        sesion.scalar(
            text(
                "SELECT coalesce(sum(inscripciones_verificadas), 0) FROM crm.rpt_jornada "
                "WHERE funcionario = 'Operador Ficticio T11'"
            )
        )
        == 0
    )
    fila = sesion.execute(
        text("SELECT resultado, datos_originales FROM crm.importacion_fila WHERE importacion_id = :id"),
        {"id": resultado["id"]},
    ).one()
    assert fila.resultado == "revision" and "FICT-T11-OTRO" in fila.datos_originales
