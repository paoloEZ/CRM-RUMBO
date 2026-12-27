"""Acciones manuales de P02 con permisos y persistencia en PostgreSQL."""

from datetime import UTC, datetime

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.main import aplicacion, app  # noqa: E402
from app.modulos.bandeja.asignacion import registrar_asignacion  # noqa: E402
from app.nucleo.bd import obtener_sesion  # noqa: E402
from tests.test_asignacion import conversacion, escalar, estado, linea, operador, sede  # noqa: E402
from tests.test_tiempo_real import poner_cookie  # noqa: E402

BANDEJA = "/bandeja/conversaciones"


@pytest.fixture
def escenario(sesion, monkeypatch):
    local = sede(sesion, "T-33 local")
    ajena = sede(sesion, "T-33 ajena")
    primero = operador(sesion, "t33-primero", local, senal=None)
    segundo = operador(sesion, "t33-segundo", local, senal=None)
    tercero = operador(sesion, "t33-tercero", ajena, senal=None)
    admin = escalar(
        sesion,
        "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
        "VALUES ('Administradora ficticia', 't33-admin@rumbo.test', 'x', 'administradora') RETURNING id",
    )
    propia = linea(sesion, "t33-propia", local)
    otra = linea(sesion, "t33-otra", ajena)
    corporativa = linea(sesion, "t33-corporativa", None)
    monkeypatch.setitem(aplicacion.dependency_overrides, obtener_sesion, lambda: sesion)
    with TestClient(app) as cliente:
        yield cliente, primero, segundo, tercero, admin, propia, otra, corporativa, local


def ruta(cid):
    return f"{BANDEJA}/{cid}"


def revision(cliente, cid):
    respuesta = cliente.get(ruta(cid))
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["acciones"]["revision"]


def hacer(cliente, cid, accion, *, version=None, **datos):
    return cliente.post(f"{ruta(cid)}/{accion}", json={"revision": version or revision(cliente, cid), **datos})


def asignar(sesion, cid, usuario, estado_inicial="asignada"):
    registrar_asignacion(sesion, cid, usuario, "rotacion", datetime.now(UTC), 10, estado=estado_inicial)


def historial_completo(sesion, cid):
    return sesion.execute(
        text(
            """
            SELECT usuario_id, motivo, asignado_por, motivo_fin
            FROM conversacion_asignacion WHERE conversacion_id = :c ORDER BY id
            """
        ),
        {"c": cid},
    ).all()


def test_permisos_operador_administradora_y_chat_ajeno_en_solo_lectura(sesion, escenario):
    cliente, primero, segundo, _, admin, propia, _, _, _ = escenario
    cid = conversacion(sesion, propia)
    asignar(sesion, cid, primero)
    assert cliente.post(f"{ruta(cid)}/tomar", json={"revision": "asignada:0:0"}).status_code == 401
    poner_cookie(cliente, primero)
    version = revision(cliente, cid)
    assert hacer(cliente, cid, "tomar", version=version).status_code == 403
    poner_cookie(cliente, segundo)
    assert cliente.get(ruta(cid)).status_code == 404
    assert cliente.get(f"{ruta(cid)}/destinos").status_code == 403
    assert hacer(cliente, cid, "tomar", version=version).status_code == 403
    assert hacer(cliente, cid, "transferir", version=version, destino_id=segundo).status_code == 403
    assert hacer(cliente, cid, "cerrar", version=version, motivo="duplicada").status_code == 403
    poner_cookie(cliente, admin)
    assert cliente.get(BANDEJA).json() == []
    assert [fila["id"] for fila in cliente.get(BANDEJA, params={"incluir_ajenas": True}).json()] == [cid]
    detalle = cliente.get(ruta(cid)).json()
    assert detalle["lectura"] and detalle["acciones"]["tomar"] is None
    assert hacer(cliente, cid, "tomar", version=version).status_code == 204
    assert estado(sesion, cid) == ("asignada", admin)
    assert historial_completo(sesion, cid) == [
        (primero, "rotacion", None, "administradora"),
        (admin, "toma", admin, None),
    ]


def test_toma_cola_sede_desborde_sin_sede_y_tope(sesion, escenario):
    cliente, primero, _, _, admin, propia, otra, corporativa, _ = escenario
    asignar(sesion, conversacion(sesion, propia), primero)
    local, ajena, sin_sede, reservada_admin = [
        conversacion(sesion, linea_id) for linea_id in (propia, otra, corporativa, otra)
    ]
    poner_cookie(cliente, primero)
    assert [
        fila["id"] for fila in cliente.get(BANDEJA, params={"incluir_cola": True}).json() if not fila["propia"]
    ] == [
        local,
        sin_sede,
    ]
    assert hacer(cliente, ajena, "tomar", version="en_cola:0:0").status_code == 403
    assert hacer(cliente, local, "tomar").status_code == 204
    assert hacer(cliente, sin_sede, "tomar").status_code == 204
    sesion.execute(text("UPDATE parametro SET valor = 'true' WHERE clave = 'asignacion.desborde_activo'"))
    assert hacer(cliente, ajena, "tomar").status_code == 204
    assert len(cliente.get(BANDEJA).json()) == 4
    sesion.execute(text("UPDATE parametro SET valor = 'false' WHERE clave = 'asignacion.desborde_activo'"))
    poner_cookie(cliente, admin)
    assert hacer(cliente, reservada_admin, "tomar").status_code == 204


def test_toma_vencida_y_exclusion_del_operador_anterior(sesion, escenario):
    cliente, primero, _, tercero, _, propia, _, _, _ = escenario
    vencida = conversacion(sesion, propia)
    asignar(sesion, vencida, primero)
    sesion.execute(
        text("UPDATE conversacion SET primera_respuesta_vence_en = now() - interval '1 minute' WHERE id = :c"),
        {"c": vencida},
    )
    devuelta = conversacion(sesion, propia)
    sesion.execute(
        text("UPDATE conversacion SET operador_excluido_id = :u WHERE id = :c"), {"u": primero, "c": devuelta}
    )
    poner_cookie(cliente, primero)
    assert "plazo" in cliente.get(ruta(devuelta)).json()["acciones"]["tomar"]
    assert hacer(cliente, devuelta, "tomar").status_code == 403
    poner_cookie(cliente, tercero)
    assert cliente.get(ruta(vencida)).json()["lectura"] is True
    assert hacer(cliente, vencida, "tomar").status_code == 204
    assert estado(sesion, vencida) == ("asignada", tercero)
    assert historial_completo(sesion, vencida) == [
        (primero, "rotacion", None, "reasignacion_tiempo"),
        (tercero, "toma", tercero, None),
    ]
    assert escalar(sesion, "SELECT reasignaciones FROM conversacion WHERE id = :c", c=vencida) == 1


def test_transferencia_tope_confirmacion_nota_y_regreso_a_cola(sesion, escenario):
    cliente, primero, segundo, tercero, _, propia, _, _, _ = escenario
    cid = conversacion(sesion, propia)
    asignar(sesion, cid, primero, "esperando_prospecto")
    asignar(sesion, conversacion(sesion, propia), segundo)
    poner_cookie(cliente, primero)
    destinos = cliente.get(f"{ruta(cid)}/destinos").json()
    assert primero not in {opcion["id"] for opcion in destinos}
    assert next(opcion for opcion in destinos if opcion["id"] == segundo)["al_tope"] is True
    datos = {"destino_id": segundo, "motivo": "  Seguimiento ficticio  "}
    advertencia = hacer(cliente, cid, "transferir", **datos)
    assert advertencia.status_code == 409 and advertencia.json()["detail"]["codigo"] == "destino_al_tope"
    assert estado(sesion, cid) == ("esperando_prospecto", primero)
    assert escalar(sesion, "SELECT count(*) FROM mensaje WHERE conversacion_id = :c", c=cid) == 0
    assert hacer(cliente, cid, "transferir", confirmar_tope=True, **datos).status_code == 204
    poner_cookie(cliente, segundo)
    assert estado(sesion, cid) == ("esperando_prospecto", segundo)
    nota = cliente.get(ruta(cid)).json()["mensajes"][0]
    assert (nota["direccion"], nota["texto"], nota["autor"]) == (
        "interna",
        "Seguimiento ficticio",
        "Funcionario de prueba",
    )
    assert hacer(cliente, cid, "transferir", destino_id=None, motivo="Nota ficticia a la cola").status_code == 204
    assert estado(sesion, cid) == ("en_cola", None)
    assert cliente.get(ruta(cid)).json()["mensajes"] == []
    poner_cookie(cliente, tercero)
    assert cliente.get(ruta(cid)).status_code == 404
    poner_cookie(cliente, primero)
    assert hacer(cliente, cid, "tomar").status_code == 204
    assert [m["texto"] for m in cliente.get(ruta(cid)).json()["mensajes"]] == [
        "Seguimiento ficticio",
        "Nota ficticia a la cola",
    ]
    assert historial_completo(sesion, cid) == [
        (primero, "rotacion", None, "transferencia"),
        (segundo, "transferencia", primero, "transferencia"),
        (primero, "toma", primero, None),
    ]


def test_transferencia_y_cierre_de_administradora_en_cola(sesion, escenario):
    cliente, primero, segundo, _, admin, propia, _, _, _ = escenario
    cid = conversacion(sesion, propia)
    otro = conversacion(sesion, propia)
    poner_cookie(cliente, admin)
    assert hacer(cliente, cid, "transferir", destino_id=None).status_code == 422
    assert hacer(cliente, cid, "transferir", destino_id=primero).status_code == 204
    assert hacer(cliente, cid, "transferir", destino_id=segundo).status_code == 204
    assert hacer(cliente, otro, "cerrar", motivo="no_aplica").status_code == 204
    assert historial_completo(sesion, cid) == [
        (primero, "administradora", admin, "administradora"),
        (segundo, "administradora", admin, None),
    ]
    assert escalar(sesion, "SELECT cerrada_por FROM conversacion WHERE id = :c", c=otro) == admin


def test_cierre_prospecto_validacion_y_reparto_de_cupo(sesion, escenario):
    cliente, primero, _, _, _, propia, _, _, local = escenario
    contacto = escalar(sesion, "INSERT INTO contacto (tipo) VALUES ('prospecto') RETURNING id")
    cid = conversacion(sesion, propia, contacto_id=contacto)
    asignar(sesion, cid, primero)
    siguiente = conversacion(sesion, propia, prioridad=1)
    sesion.execute(text("DELETE FROM horario_atencion"))
    sesion.execute(
        text(
            "INSERT INTO horario_atencion (dia_semana, hora_inicio, hora_fin) "
            "SELECT dia, '00:00'::time, '24:00'::time FROM generate_series(1, 7) dia"
        )
    )
    sesion.execute(text("UPDATE usuario SET ultima_senal_en = now() WHERE id = :u"), {"u": primero})
    poner_cookie(cliente, primero)
    assert hacer(cliente, cid, "cerrar", motivo="sin_respuesta").status_code == 422
    assert hacer(cliente, cid, "cerrar", motivo="resuelta").status_code == 422
    periodo = escalar(
        sesion,
        "INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) "
        "VALUES ('1/2099', current_date - 1, current_date + 1) RETURNING id",
    )
    lead = escalar(
        sesion,
        "INSERT INTO lead (contacto_id, sede_id, periodo_id) VALUES (:contacto, :sede, :periodo) RETURNING id",
        contacto=contacto,
        sede=local,
        periodo=periodo,
    )
    sesion.execute(text("UPDATE conversacion SET lead_id = :lead WHERE id = :c"), {"lead": lead, "c": cid})
    assert "carrera" in cliente.get(ruta(cid)).json()["acciones"]["resuelta"]
    assert hacer(cliente, cid, "cerrar", motivo="resuelta").status_code == 422
    sesion.execute(text("UPDATE lead SET carrera_id = (SELECT min(id) FROM carrera) WHERE id = :id"), {"id": lead})
    assert hacer(cliente, cid, "cerrar", motivo="resuelta").status_code == 204
    assert cliente.get(ruta(cid)).status_code == 404
    assert [fila["id"] for fila in cliente.get(BANDEJA).json()] == [siguiente]
    assert historial_completo(sesion, cid) == [(primero, "rotacion", None, "cierre")]
    assert historial_completo(sesion, siguiente) == [(primero, "rotacion", None, None)]
    assert escalar(sesion, "SELECT motivo_cierre FROM conversacion WHERE id = :c", c=cid) == "resuelta"
