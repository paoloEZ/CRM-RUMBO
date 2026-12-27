"""Lectura del chat de la bandeja con PostgreSQL real (T-18)."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.main import aplicacion, app  # noqa: E402
from app.nucleo.autenticacion import UsuarioActual, usuario_actual  # noqa: E402
from app.nucleo.bd import obtener_sesion  # noqa: E402


@pytest.fixture
def chat(sesion, monkeypatch):
    ids = (
        sesion.execute(
            text(
                """
            INSERT INTO usuario (nombre, email, hash_contrasena, rol)
            VALUES ('Operador de prueba', 'chat-t18@rumbo.test', 'x', 'operador'),
                   ('Segundo operador de prueba', 'otro-chat-t18@rumbo.test', 'x', 'operador')
            RETURNING id
            """
            )
        )
        .scalars()
        .all()
    )
    linea = sesion.execute(
        text(
            """
            INSERT INTO linea (canal, nombre, externo_id, es_prueba)
            VALUES ('whatsapp', 'Línea ficticia T-18', 't18-chat-ficticio', true) RETURNING id
            """
        )
    ).scalar_one()
    contacto = sesion.execute(
        text("INSERT INTO contacto (nombre) VALUES ('Prospecto ficticio T-18') RETURNING id")
    ).scalar_one()
    conversacion = sesion.execute(
        text(
            """
            INSERT INTO conversacion (contacto_id, linea_id, operador_id, estado)
            VALUES (:c, :l, :u, 'asignada') RETURNING id
            """
        ),
        {"c": contacto, "l": linea, "u": ids[0]},
    ).scalar_one()
    usuario = UsuarioActual(ids[0], "Operador de prueba", "chat-t18@rumbo.test", "operador")
    monkeypatch.setitem(aplicacion.dependency_overrides, obtener_sesion, lambda: sesion)
    monkeypatch.setitem(aplicacion.dependency_overrides, usuario_actual, lambda: usuario)
    with TestClient(app) as cliente:
        yield cliente, conversacion, ids


def test_chat_propio_ordenado_con_autor_y_entrega(sesion, chat):
    cliente, cid, ids = chat
    sesion.execute(
        text(
            """
            INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, autor_usuario_id, texto,
                                 estado_entrega, creado_en, externo_id, payload)
            VALUES (:c, 'saliente', 'operador', :u, 'Respuesta ficticia', 'entregado',
                    '2026-12-21 15:02:00+00', 'wamid.t18.salida', '{"dato":"interno"}'),
                   (:c, 'entrante', 'prospecto', NULL, 'Consulta ficticia', 'recibido',
                    '2026-12-21 15:01:00+00', 'wamid.t18.entrada', '{"dato":"interno"}')
            """
        ),
        {"c": cid, "u": ids[0]},
    )

    respuesta = cliente.get(f"/bandeja/conversaciones/{cid}")
    assert respuesta.status_code == 200
    assert respuesta.headers["cache-control"] == "no-store"
    detalle = respuesta.json()
    assert detalle["contacto"] == "Prospecto ficticio T-18"
    assert detalle["linea"] == "Línea ficticia T-18"
    assert detalle["hay_anteriores"] is False
    assert [(m["autor_tipo"], m["texto"], m["estado_entrega"]) for m in detalle["mensajes"]] == [
        ("prospecto", "Consulta ficticia", "recibido"),
        ("operador", "Respuesta ficticia", "entregado"),
    ]
    assert all("payload" not in m and "externo_id" not in m for m in detalle["mensajes"])


def test_chat_inaccesible_si_es_ajeno_o_si_ya_salio_de_la_bandeja(sesion, chat):
    cliente, cid, ids = chat
    ruta = f"/bandeja/conversaciones/{cid}"
    sesion.execute(text("UPDATE conversacion SET operador_id = :u WHERE id = :c"), {"u": ids[1], "c": cid})
    ajena = cliente.get(ruta)
    inexistente = cliente.get("/bandeja/conversaciones/9223372036854775807")
    assert ajena.status_code == inexistente.status_code == 404
    assert ajena.json() == inexistente.json()

    sesion.execute(
        text(
            "UPDATE conversacion SET operador_id = :u, estado = 'cerrada', "
            "cerrada_en = now(), motivo_cierre = 'resuelta' WHERE id = :c"
        ),
        {"u": ids[0], "c": cid},
    )
    cerrada = cliente.get(ruta)
    assert cerrada.status_code == 404
    assert cerrada.json() == ajena.json()


def test_chat_muestra_los_ultimos_50_mensajes_en_orden(sesion, chat):
    cliente, cid, _ = chat
    sesion.execute(
        text(
            """
            INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en)
            SELECT :id, 'entrante', 'prospecto', cast(n AS text), now() + n * interval '1 second'
            FROM generate_series(1, 51) AS n
            """
        ),
        {"id": cid},
    )

    detalle = cliente.get(f"/bandeja/conversaciones/{cid}").json()
    assert detalle["hay_anteriores"] is True
    assert [m["texto"] for m in detalle["mensajes"]] == [str(n) for n in range(2, 52)]

    primera_visible = detalle["mensajes"][0]["id"]
    anterior = cliente.get(f"/bandeja/conversaciones/{cid}", params={"antes": primera_visible}).json()
    assert anterior["hay_anteriores"] is False
    assert [m["texto"] for m in anterior["mensajes"]] == ["1"]


def test_historial_cerrado_del_contacto_en_solo_lectura(sesion, chat):
    cliente, cid, ids = chat
    anterior = sesion.scalar(
        text(
            """
            INSERT INTO conversacion (contacto_id, linea_id, operador_id, estado, cerrada_en, motivo_cierre)
            SELECT contacto_id, linea_id, :operador, 'cerrada', now(), 'resuelta' FROM conversacion WHERE id = :id
            RETURNING id
            """
        ),
        {"operador": ids[1], "id": cid},
    )
    ajena = sesion.scalar(
        text(
            """
            WITH nuevo AS (INSERT INTO contacto DEFAULT VALUES RETURNING id)
            INSERT INTO conversacion (contacto_id, linea_id, estado, cerrada_en, motivo_cierre)
            SELECT nuevo.id, cv.linea_id, 'cerrada', now(), 'resuelta' FROM nuevo, conversacion cv WHERE cv.id = :id
            RETURNING conversacion.id
            """
        ),
        {"id": cid},
    )
    ruta = f"/bandeja/conversaciones/{cid}"
    ficha = cliente.get(ruta).json()["ficha"]
    assert [(fila["id"], fila["operador"], fila["motivo_cierre"]) for fila in ficha["anteriores"]] == [
        (anterior, "Segundo operador de prueba", "resuelta")
    ]
    assert cliente.get(ruta, params={"anterior": anterior}).json()["lectura"] is True
    assert cliente.get(ruta, params={"anterior": ajena}).status_code == 404


def test_cola_respeta_sedes_y_desborde(sesion, chat):
    cliente, cid, ids = chat
    sede = sesion.scalar(text("SELECT id FROM sede ORDER BY id LIMIT 1"))
    sesion.execute(
        text("UPDATE linea SET sede_id = :s WHERE id = (SELECT linea_id FROM conversacion WHERE id = :c)"),
        {"s": sede, "c": cid},
    )
    sesion.execute(text("UPDATE conversacion SET estado = 'en_cola', operador_id = NULL WHERE id = :c"), {"c": cid})
    ruta = f"/bandeja/conversaciones/{cid}"
    cola = "/bandeja/conversaciones?incluir_cola=true"
    assert cliente.get(cola).json() == []
    assert cliente.get(ruta).status_code == 404
    sesion.execute(text("UPDATE parametro SET valor = 'true' WHERE clave = 'asignacion.desborde_activo'"))
    assert cliente.get(cola).json()[0]["id"] == cid
    assert cliente.get(ruta).json()["lectura"] is True
    sesion.execute(text("UPDATE parametro SET valor = 'false' WHERE clave = 'asignacion.desborde_activo'"))
    sesion.execute(text("INSERT INTO usuario_sede (usuario_id, sede_id) VALUES (:u, :s)"), {"u": ids[0], "s": sede})
    assert cliente.get(cola).json()[0]["estado"] == "en_cola"
    assert cliente.get("/bandeja/conversaciones").json() == []
    assert cliente.post(ruta + "/mensajes", json={"tipo": "texto", "texto": "Prueba"}).status_code == 403
