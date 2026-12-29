"""Estado de operador, señal de sesión y reparto en PostgreSQL (T-19)."""

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.canales.meta.eventos import leer  # noqa: E402
from app.main import aplicacion, app  # noqa: E402
from app.modulos.bandeja.asignacion import asignar_conversacion  # noqa: E402
from app.modulos.bandeja.recepcion import procesar  # noqa: E402
from app.modulos.bandeja.temporizadores import procesar_temporizadores  # noqa: E402
from app.nucleo.bd import obtener_sesion  # noqa: E402
from tests import muestras_meta  # noqa: E402
from tests.test_acciones_bandeja import asignar, historial_completo  # noqa: E402
from tests.test_asignacion import conversacion, escalar, estado, linea, operador, sede  # noqa: E402
from tests.test_tiempo_real import poner_cookie  # noqa: E402

RUTA = "/bandeja/disponibilidad"
EXTERNO = "t19-prueba"


@pytest.fixture
def escenario(sesion, monkeypatch):
    local = sede(sesion, "T-19")
    primero = operador(sesion, "t19-primero", local, senal=None)
    segundo = operador(sesion, "t19-segundo", local, senal=None)
    canal = linea(sesion, EXTERNO, local)
    sesion.execute(
        text("UPDATE usuario SET estado_disponibilidad = 'desconectado' WHERE id IN (:a, :b)"),
        {"a": primero, "b": segundo},
    )
    sesion.execute(text("DELETE FROM horario_atencion"))
    sesion.execute(
        text(
            "INSERT INTO horario_atencion (dia_semana, hora_inicio, hora_fin) "
            "SELECT dia, '00:00'::time, '24:00'::time FROM generate_series(1, 7) dia"
        )
    )
    monkeypatch.setitem(aplicacion.dependency_overrides, obtener_sesion, lambda: sesion)
    with TestClient(app) as cliente:
        yield cliente, primero, segundo, canal


def cambiar(cliente, nuevo):
    return cliente.post(RUTA, json={"estado": nuevo})


def test_senal_requiere_sesion_y_no_renueva_cookie_ni_cambia_estado(sesion, escenario):
    cliente, primero, segundo, _ = escenario
    assert cliente.post(RUTA + "/senal").status_code == 401
    assert cambiar(cliente, "disponible").status_code == 401
    poner_cookie(cliente, primero, timedelta(seconds=-1))
    assert cliente.post(RUTA + "/senal").status_code == 401
    poner_cookie(cliente, primero)
    respuesta = cliente.post(RUTA + "/senal")
    assert respuesta.json() == {"estado": "desconectado"}
    assert respuesta.headers["Cache-Control"] == "no-store"
    assert "Set-Cookie" not in respuesta.headers
    assert escalar(sesion, "SELECT ultima_senal_en FROM usuario WHERE id = :id", id=primero) is not None
    assert escalar(sesion, "SELECT ultima_senal_en FROM usuario WHERE id = :id", id=segundo) is None
    assert escalar(sesion, "SELECT count(*) FROM usuario_estado_historial WHERE usuario_id = :id", id=primero) == 0
    assert cambiar(cliente, "ausente").status_code == 422


@pytest.mark.parametrize("rol, recibe", [("administradora", False), ("administradora", True), ("admin_tecnico", True)])
def test_disponibilidad_de_otro_rol_depende_del_permiso_de_asignacion(sesion, escenario, rol, recibe):
    cliente, primero, _, _ = escenario
    sesion.execute(
        text("UPDATE usuario SET rol = :rol, recibe_asignaciones = :recibe WHERE id = :id"),
        {"rol": rol, "recibe": recibe, "id": primero},
    )
    poner_cookie(cliente, primero)
    senal = cliente.post(RUTA + "/senal")
    cambio = cambiar(cliente, "disponible")
    if rol == "admin_tecnico":
        assert senal.status_code == cambio.status_code == 403
    elif recibe:
        assert senal.json() == {"estado": "desconectado"}
        assert cambio.json() == {"estado": "disponible"}
    else:
        assert senal.status_code == 200 and senal.json() is None
        assert cambio.status_code == 403


def test_disponible_reparte_al_momento_y_pausa_conserva_sus_conversaciones(sesion, escenario):
    cliente, primero, _, canal = escenario
    normal = conversacion(sesion, canal)
    prioritaria = conversacion(sesion, canal, prioridad=1)
    poner_cookie(cliente, primero)
    assert cambiar(cliente, "disponible").json() == {"estado": "disponible"}
    assert estado(sesion, prioritaria) == ("asignada", primero)
    assert estado(sesion, normal) == ("en_cola", None)
    assert cambiar(cliente, "disponible").status_code == 200
    assert cambiar(cliente, "pausa").json() == {"estado": "pausa"}
    sesion.execute(text("UPDATE usuario SET tope_conversaciones = 2 WHERE id = :id"), {"id": primero})
    assert estado(sesion, prioritaria) == ("asignada", primero)
    assert asignar_conversacion(sesion, normal) is None
    historial = sesion.execute(
        text("SELECT estado, desde FROM usuario_estado_historial WHERE usuario_id = :id ORDER BY id"), {"id": primero}
    ).all()
    assert [fila.estado for fila in historial] == ["disponible", "pausa"]
    assert historial[-1].desde == escalar(sesion, "SELECT estado_cambiado_en FROM usuario WHERE id = :id", id=primero)


def test_desconexion_expresa_devuelve_pendientes_y_conserva_espera(sesion, escenario):
    cliente, primero, _, canal = escenario
    poner_cookie(cliente, primero)
    assert cambiar(cliente, "disponible").status_code == 200
    chats = {inicial: conversacion(sesion, canal) for inicial in ("asignada", "en_atencion", "esperando_prospecto")}
    for inicial, cid in chats.items():
        asignar(sesion, cid, primero, inicial)
    assert cambiar(cliente, "desconectado").json() == {"estado": "desconectado"}
    for inicial in ("asignada", "en_atencion"):
        cid = chats[inicial]
        assert estado(sesion, cid) == ("en_cola", None)
        assert historial_completo(sesion, cid) == [(primero, "rotacion", None, "desconexion")]
        assert escalar(sesion, "SELECT primera_respuesta_vence_en FROM conversacion WHERE id = :id", id=cid) is None
    espera = chats["esperando_prospecto"]
    assert estado(sesion, espera) == ("esperando_prospecto", primero)
    assert historial_completo(sesion, espera) == [(primero, "rotacion", None, None)]


@pytest.mark.parametrize("en_horario", [True, False])
def test_mensaje_a_operador_desconectado_cierra_turno_y_reparte_segun_horario(sesion, escenario, en_horario):
    cliente, primero, segundo, canal = escenario
    contacto = escalar(sesion, "INSERT INTO contacto DEFAULT VALUES RETURNING id")
    sesion.execute(
        text("INSERT INTO contacto_identidad (contacto_id, canal, externo_id) VALUES (:id, 'whatsapp', :externo)"),
        {"id": contacto, "externo": "T19-Prospecto-Ficticio"},
    )
    cid = conversacion(sesion, canal, contacto_id=contacto)
    asignar(sesion, cid, primero, "esperando_prospecto")
    poner_cookie(cliente, segundo)
    assert cambiar(cliente, "disponible").status_code == 200
    if not en_horario:
        sesion.execute(text("DELETE FROM horario_atencion"))
    mensaje = muestras_meta.mensaje(
        "wamid.T19.ficticio", bsuid="T19-Prospecto-Ficticio", telefono=None, momento=int(datetime.now(UTC).timestamp())
    )
    mensaje["entry"][0]["changes"][0]["value"]["metadata"]["phone_number_id"] = EXTERNO
    assert procesar(sesion, leer(mensaje)) == {"entrante_guardado": 1}
    assert estado(sesion, cid) == (("asignada", segundo) if en_horario else ("en_cola", None))
    historial = [(primero, "rotacion", None, "desconexion")]
    if en_horario:
        historial.append((segundo, "rotacion", None, None))
    assert historial_completo(sesion, cid) == historial


def test_senal_vencida_quita_elegibilidad_sin_desconectar_automaticamente(sesion, escenario):
    cliente, primero, _, canal = escenario
    poner_cookie(cliente, primero)
    assert cambiar(cliente, "disponible").status_code == 200
    propia = conversacion(sesion, canal)
    asignar(sesion, propia, primero, "en_atencion")
    otra = conversacion(sesion, canal)
    sesion.execute(
        text(
            "UPDATE usuario SET ultima_senal_en = now() - interval '30 minutes', tope_conversaciones = 2 WHERE id = :id"
        ),
        {"id": primero},
    )
    assert procesar_temporizadores(sesion, ahora=datetime.now(UTC))["asignadas"] == 0
    assert estado(sesion, propia) == ("en_atencion", primero)
    assert estado(sesion, otra) == ("en_cola", None)
    assert escalar(sesion, "SELECT estado_disponibilidad FROM usuario WHERE id = :id", id=primero) == "disponible"
