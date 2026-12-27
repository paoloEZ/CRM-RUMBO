"""Ficha de P02, transiciones e interoperabilidad con el cruce (T-20)."""

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.canales.meta.eventos import leer  # noqa: E402
from app.main import aplicacion, app  # noqa: E402
from app.modulos.bandeja.recepcion import procesar  # noqa: E402
from app.modulos.leads.etapas import TransicionInvalida, cambiar_etapa  # noqa: E402
from app.nucleo.bd import obtener_sesion  # noqa: E402
from tests import muestras_meta  # noqa: E402
from tests.test_acciones_bandeja import asignar, hacer  # noqa: E402
from tests.test_asignacion import conversacion, escalar, linea, operador, sede  # noqa: E402
from tests.test_tiempo_real import poner_cookie  # noqa: E402

RUTA = "/bandeja/conversaciones"
LINEA = "t20-ficticia"


@pytest.fixture
def escenario(sesion, monkeypatch):
    sede_id = sede(sesion, "T-20")
    primero = operador(sesion, "t20-propietario", sede_id, senal=None)
    segundo = operador(sesion, "t20-ajeno", sede_id, senal=None)
    admin = escalar(
        sesion,
        "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
        "VALUES ('Administradora ficticia', 't20-admin@rumbo.test', 'x', 'administradora') RETURNING id",
    )
    lider = linea(sesion, LINEA, sede_id)
    contacto = escalar(sesion, "INSERT INTO contacto DEFAULT VALUES RETURNING id")
    cid = conversacion(sesion, lider, contacto_id=contacto)
    asignar(sesion, cid, primero)
    periodo = escalar(
        sesion,
        "INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) "
        "VALUES ('2/2098', current_date - 1, current_date + 2) RETURNING id",
    )
    carrera = escalar(sesion, "INSERT INTO carrera (nombre) VALUES ('Carrera ficticia T-20') RETURNING id")

    def sesion_de_solicitud():
        with sesion.begin_nested():
            yield sesion

    monkeypatch.setitem(aplicacion.dependency_overrides, obtener_sesion, sesion_de_solicitud)
    with TestClient(app) as cliente:
        poner_cookie(cliente, primero)
        yield cliente, cid, contacto, primero, segundo, admin, sede_id, carrera, periodo


@pytest.fixture
def periodo_historico(sesion):
    return escalar(
        sesion,
        "INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) "
        "VALUES ('1/2098', current_date - 30, current_date - 2) RETURNING id",
    )


def ficha(cliente, cid):
    respuesta = cliente.get(f"{RUTA}/{cid}")
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["ficha"]


def guardar(cliente, cid, *, revision=None, **cambios):
    return cliente.patch(
        f"{RUTA}/{cid}/ficha", json={"revision": revision or ficha(cliente, cid)["revision"], **cambios}
    )


def test_crear_calificar_y_cerrar_prospecto_con_tutor_e_interes(sesion, escenario):
    cliente, cid, contacto, primero, _, _, sede_id, carrera, periodo = escenario
    assert ficha(cliente, cid)["periodo"] is None
    assert guardar(cliente, cid, tipo="prospecto").status_code == 204
    assert hacer(cliente, cid, "cerrar", motivo="resuelta").status_code == 422
    adicional = escalar(sesion, "INSERT INTO carrera (nombre) VALUES ('Carrera ficticia adicional') RETURNING id")
    respuesta = guardar(
        cliente,
        cid,
        nombre="Prospecto ficticio",
        edad_declarada=17,
        sexo="prefiere_no_decir",
        sede_id=sede_id,
        carrera_id=carrera,
        carreras_adicionales=[carrera, adicional],
        intencion_inscripcion=True,
        tutor={"nombre": "Tutor ficticio", "parentesco": "padre", "telefono": "70002001"},
    )
    assert respuesta.status_code == 204, respuesta.text
    datos = ficha(cliente, cid)
    assert (datos["etapa"], datos["periodo"], datos["completa"]) == ("calificado", "2/2098", True)
    assert datos["intencion_inscripcion_en"] is not None and datos["carreras_adicionales"] == [adicional]
    assert (datos["tutor"], datos["tutor_parentesco"], datos["tutor_telefono"]) == (
        "Tutor ficticio",
        "padre",
        "+59170002001",
    )
    assert [(h["etapa_nueva"], h["origen"]) for h in datos["historial_etapas"]] == [
        ("calificado", "sistema"),
        ("nuevo", "manual"),
    ]
    assert sesion.execute(
        text(
            """
            SELECT c.tutor_parentesco, tutor.tipo, ld.periodo_id, ld.operador_ultimo_id, c.edad_declarada_en
            FROM contacto c JOIN contacto tutor ON tutor.id = c.tutor_contacto_id
            JOIN conversacion cv ON cv.contacto_id = c.id JOIN lead ld ON ld.id = cv.lead_id WHERE c.id = :id
            """
        ),
        {"id": contacto},
    ).one()[:4] == ("padre", "tutor", periodo, primero)
    assert escalar(sesion, "SELECT edad_declarada_en IS NOT NULL FROM contacto WHERE id = :id", id=contacto)
    assert hacer(cliente, cid, "cerrar", motivo="resuelta").status_code == 204


def test_permisos_autoria_y_conflicto_de_ficha(escenario):
    cliente, cid, _, primero, segundo, admin, _, _, _ = escenario
    version = ficha(cliente, cid)["revision"]
    cliente.cookies.clear()
    assert guardar(cliente, cid, revision=version, nombre="Prueba").status_code == 401
    poner_cookie(cliente, segundo)
    assert guardar(cliente, cid, revision=version, nombre="Prueba").status_code == 404
    poner_cookie(cliente, admin)
    assert ficha(cliente, cid)["editable"] is True
    assert guardar(cliente, cid, revision=version, nombre="Persona ficticia").status_code == 204
    poner_cookie(cliente, primero)
    assert guardar(cliente, cid, revision=version, nombre="Edición anterior").status_code == 409
    assert cliente.get(f"{RUTA}/{cid}").json()["contacto"] == "Persona ficticia"
    assert cliente.get("/bandeja/catalogos-ficha").headers["cache-control"] == "no-store"


def test_ficha_incompleta_catalogos_inexistentes_y_tutor_de_un_adulto_rollback(escenario):
    cliente, cid, _, _, _, _, sede_id, carrera, _ = escenario
    assert guardar(cliente, cid, tipo="prospecto", sede_id=sede_id, carrera_id=carrera).status_code == 204
    assert ficha(cliente, cid)["etapa"] == "calificado"
    assert ficha(cliente, cid)["completa"] is False
    assert guardar(cliente, cid, departamento_id=9999).status_code == 422
    assert guardar(cliente, cid, carrera_id=99999999).status_code == 422
    assert guardar(cliente, cid, sede_id=None).status_code == 422
    assert (
        guardar(cliente, cid, edad_declarada=24, tutor={"nombre": "Tutor ficticio", "parentesco": "madre"}).status_code
        == 422
    )
    assert ficha(cliente, cid)["edad"] is None


def test_seguimiento_perdida_y_reactivacion_por_respuesta_del_prospecto(sesion, escenario):
    cliente, cid, contacto, _, _, _, sede_id, carrera, _ = escenario
    assert guardar(cliente, cid, tipo="prospecto", sede_id=sede_id, carrera_id=carrera).status_code == 204
    assert guardar(cliente, cid, etapa="informado").status_code == 204
    assert guardar(cliente, cid, etapa="en_seguimiento").status_code == 204
    assert guardar(cliente, cid, etapa="informado").status_code == 409
    assert guardar(cliente, cid, etapa="perdido").status_code == 409
    motivo = escalar(sesion, "SELECT min(id) FROM motivo_perdida WHERE activo")
    assert guardar(cliente, cid, etapa="perdido", motivo_id=motivo, motivo_detalle="Caso ficticio").status_code == 204
    datos = ficha(cliente, cid)
    assert datos["etapa"] == "perdido" and datos["motivo_perdida_detalle"] == "Caso ficticio"
    assert guardar(cliente, cid, etapa="en_seguimiento").status_code == 409
    sesion.execute(
        text("INSERT INTO contacto_identidad (contacto_id, canal, externo_id) VALUES (:id, 'whatsapp', 'T20-FIC')"),
        {"id": contacto},
    )
    ahora = datetime.now(UTC)
    for wamid, momento in [
        ("wamid.T20.anterior", ahora - timedelta(days=1)),
        ("wamid.T20.nuevo", ahora + timedelta(seconds=2)),
    ]:
        evento = muestras_meta.mensaje(wamid, bsuid="T20-FIC", telefono=None, momento=int(momento.timestamp()))
        evento["entry"][0]["changes"][0]["value"]["metadata"]["phone_number_id"] = LINEA
        assert procesar(sesion, leer(evento)) == {"entrante_guardado": 1}
        if wamid.endswith("anterior"):
            assert ficha(cliente, cid)["etapa"] == "perdido"
    datos = ficha(cliente, cid)
    assert datos["etapa"] == "en_seguimiento" and datos["motivo_perdida"] is None
    assert datos["historial_etapas"][0]["origen"] == "sistema"
    assert datos["historial_etapas"][0]["etapa_anterior"] == "perdido"


def test_ficha_vincula_el_periodo_vigente_y_cuenta_intencion_una_vez(sesion, escenario):
    cliente, cid, contacto, _, _, _, sede_id, carrera, periodo = escenario
    anterior = escalar(
        sesion,
        "INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) "
        "VALUES ('1/2098', current_date - 2, current_date + 2) RETURNING id",
    )
    previo = escalar(
        sesion,
        """
        INSERT INTO lead (contacto_id, periodo_id, sede_id, carrera_id, etapa, intencion_inscripcion_en)
        VALUES (:id, :periodo, :sede, :carrera, 'calificado', now() - interval '1 day') RETURNING id
        """,
        id=contacto,
        periodo=anterior,
        sede=sede_id,
        carrera=carrera,
    )
    sesion.execute(text("UPDATE conversacion SET lead_id = :previo WHERE id = :id"), {"previo": previo, "id": cid})
    assert ficha(cliente, cid)["periodo"] is None
    assert guardar(cliente, cid, tipo="prospecto", intencion_inscripcion=True).status_code == 204
    assert hacer(cliente, cid, "cerrar", motivo="resuelta").status_code == 422
    assert guardar(cliente, cid, sede_id=sede_id, carrera_id=carrera).status_code == 204
    assert (
        escalar(
            sesion, "SELECT periodo_id FROM lead WHERE id = (SELECT lead_id FROM conversacion WHERE id = :id)", id=cid
        )
        == periodo
    )
    assert (
        escalar(
            sesion,
            "SELECT count(*) FROM lead WHERE contacto_id = :id AND intencion_inscripcion_en IS NOT NULL",
            id=contacto,
        )
        == 1
    )
    assert hacer(cliente, cid, "cerrar", motivo="resuelta").status_code == 204


@pytest.mark.parametrize(
    ("historico_completo", "vigente_completo", "estado_http"),
    [
        pytest.param(True, False, 422, id="historico-completo-vigente-incompleto"),
        pytest.param(False, True, 204, id="historico-incompleto-vigente-completo"),
        pytest.param(True, None, 422, id="historico-completo-sin-lead-vigente"),
        pytest.param(None, True, 204, id="vigente-completo-sin-lead-vinculado"),
    ],
)
def test_cierre_directo_valida_el_lead_de_la_ficha(
    sesion, escenario, periodo_historico, historico_completo, vigente_completo, estado_http
):
    cliente, cid, contacto, _, _, _, sede_id, carrera, periodo = escenario
    sesion.execute(text("UPDATE contacto SET tipo = 'prospecto' WHERE id = :id"), {"id": contacto})
    historico = None
    vigente = None
    if historico_completo is not None:
        historico = escalar(
            sesion,
            "INSERT INTO lead (contacto_id, periodo_id, sede_id, carrera_id) "
            "VALUES (:contacto, :periodo, :sede, :carrera) RETURNING id",
            contacto=contacto,
            periodo=periodo_historico,
            sede=sede_id,
            carrera=carrera if historico_completo else None,
        )
        sesion.execute(text("UPDATE conversacion SET lead_id = :lead WHERE id = :id"), {"lead": historico, "id": cid})
    if vigente_completo is not None:
        vigente = escalar(
            sesion,
            "INSERT INTO lead (contacto_id, periodo_id, sede_id, carrera_id) "
            "VALUES (:contacto, :periodo, :sede, :carrera) RETURNING id",
            contacto=contacto,
            periodo=periodo,
            sede=sede_id,
            carrera=carrera if vigente_completo else None,
        )

    chat = cliente.get(f"{RUTA}/{cid}").json()
    assert chat["ficha"]["periodo"] == ("2/2098" if vigente is not None else None)
    assert chat["ficha"]["carrera_id"] == (carrera if vigente_completo else None)
    respuesta = hacer(cliente, cid, "cerrar", version=chat["acciones"]["revision"], motivo="resuelta")
    assert respuesta.status_code == estado_http, respuesta.text
    assert (chat["acciones"]["resuelta"] is None) == (estado_http == 204)
    cierre = sesion.execute(
        text("SELECT estado, motivo_cierre, lead_id FROM conversacion WHERE id = :id"), {"id": cid}
    ).one()
    assert cierre == (("cerrada", "resuelta", vigente) if estado_http == 204 else ("asignada", None, historico))
    if historico is not None:
        assert sesion.execute(
            text("SELECT periodo_id, sede_id, carrera_id, etapa FROM lead WHERE id = :id"), {"id": historico}
        ).one() == (periodo_historico, sede_id, carrera if historico_completo else None, "nuevo")


def test_recepcion_actualiza_el_vinculo_al_periodo_vigente_sin_retroceder(sesion, escenario, periodo_historico):
    cliente, cid, contacto, _, _, _, sede_id, carrera, periodo = escenario
    historico = escalar(
        sesion,
        "INSERT INTO lead (contacto_id, periodo_id) VALUES (:contacto, :periodo) RETURNING id",
        contacto=contacto,
        periodo=periodo_historico,
    )
    vigente = escalar(
        sesion,
        "INSERT INTO lead (contacto_id, periodo_id, sede_id, carrera_id, etapa) "
        "VALUES (:contacto, :periodo, :sede, :carrera, 'calificado') RETURNING id",
        contacto=contacto,
        periodo=periodo,
        sede=sede_id,
        carrera=carrera,
    )
    sesion.execute(text("UPDATE contacto SET tipo = 'prospecto' WHERE id = :id"), {"id": contacto})
    sesion.execute(text("UPDATE conversacion SET lead_id = :lead WHERE id = :id"), {"lead": historico, "id": cid})
    sesion.execute(
        text("INSERT INTO contacto_identidad (contacto_id, canal, externo_id) VALUES (:id, 'whatsapp', 'T20-PERIODO')"),
        {"id": contacto},
    )

    ahora = datetime.now(UTC)
    for wamid, momento in [("wamid.T20.vigente", ahora), ("wamid.T20.atrasado", ahora - timedelta(days=4))]:
        evento = muestras_meta.mensaje(wamid, bsuid="T20-PERIODO", telefono=None, momento=int(momento.timestamp()))
        evento["entry"][0]["changes"][0]["value"]["metadata"]["phone_number_id"] = LINEA
        assert procesar(sesion, leer(evento)) == {"entrante_guardado": 1}
        assert escalar(sesion, "SELECT lead_id FROM conversacion WHERE id = :id", id=cid) == vigente

    assert ficha(cliente, cid)["periodo"] == "2/2098"
    assert hacer(cliente, cid, "cerrar", motivo="resuelta").status_code == 204
    assert escalar(sesion, "SELECT etapa FROM lead WHERE id = :id", id=historico) == "nuevo"


def test_inscripcion_solo_por_cruce_confirmado_y_es_final(sesion, escenario):
    cliente, cid, contacto, primero, _, _, _, _, periodo = escenario
    assert guardar(cliente, cid, tipo="prospecto", etapa="inscrito").status_code == 422
    assert guardar(cliente, cid, tipo="prospecto").status_code == 204
    lead = escalar(sesion, "SELECT lead_id FROM conversacion WHERE id = :id", id=cid)
    importacion = escalar(
        sesion,
        "INSERT INTO importacion (tipo, nombre_archivo, periodo_id, creado_por) "
        "VALUES ('inscritos', 'ficticio.xlsx', :periodo, :usuario) RETURNING id",
        periodo=periodo,
        usuario=primero,
    )
    inscrito = escalar(
        sesion,
        "INSERT INTO inscrito (periodo_id, nombre_completo, nombre_normalizado, importacion_id) "
        "VALUES (:periodo, 'Persona ficticia', 'persona ficticia', :importacion) RETURNING id",
        periodo=periodo,
        importacion=importacion,
    )
    with pytest.raises(TransicionInvalida, match="mismo prospecto y periodo"):
        cambiar_etapa(sesion, lead, "inscrito", "sistema", inscrito_id=inscrito)
    sesion.execute(
        text("UPDATE inscrito SET estado_cruce = 'automatico', contacto_id = :contacto WHERE id = :id"),
        {"contacto": contacto, "id": inscrito},
    )
    assert cambiar_etapa(sesion, lead, "inscrito", "sistema", inscrito_id=inscrito)
    assert not cambiar_etapa(sesion, lead, "inscrito", "sistema", inscrito_id=inscrito)
    assert guardar(cliente, cid, etapa="perdido").status_code == 409
    datos = ficha(cliente, cid)
    assert datos["etapa"] == "inscrito" and datos["etapas_manuales"] == []
    assert [c["etapa_nueva"] for c in datos["historial_etapas"]].count("inscrito") == 1
