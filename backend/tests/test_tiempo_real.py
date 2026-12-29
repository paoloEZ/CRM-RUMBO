"""Recepción de avisos privados, confirmados en PostgreSQL (T-17)."""

import json
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier, Event
from uuid import uuid4

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("psycopg")
pytest.importorskip("sqlalchemy")

import httpx  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic import SecretStr  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from app.canales.meta import webhook  # noqa: E402
from app.canales.meta.eventos import EcoApp, EstadoEntrega, Lectura  # noqa: E402
from app.canales.meta.firma import firma_esperada  # noqa: E402
from app.main import app  # noqa: E402
from app.modulos.bandeja import acciones, envio  # noqa: E402
from app.modulos.bandeja.asignacion import asignar_conversacion  # noqa: E402
from app.modulos.bandeja.avisos import notificar_entrada  # noqa: E402
from app.modulos.bandeja.recepcion import procesar  # noqa: E402
from app.modulos.bandeja.temporizadores import cerrar_por_inactividad, procesar_temporizadores  # noqa: E402
from app.nucleo.autenticacion import COOKIE  # noqa: E402
from app.nucleo.config import obtener_config  # noqa: E402
from app.nucleo.tokens import crear_token  # noqa: E402
from tests import muestras_meta  # noqa: E402

ORIGEN = {"Origin": "http://testserver"}


@pytest.fixture
def bandeja_confirmada():
    """Filas sintéticas visibles para el webhook, el socket y sus conexiones independientes."""
    try:
        motor = create_engine(obtener_config().database_url, poolclass=NullPool)
        with motor.connect():
            pass
    except OperationalError:
        pytest.skip("no hay base de datos disponible")

    etiqueta = uuid4().hex
    linea_externa = f"T17-{etiqueta}"
    with Session(motor) as sesion, sesion.begin():
        uid = sesion.execute(
            text(
                "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
                "VALUES ('Operador de prueba', :correo, 'x', 'operador') RETURNING id"
            ),
            {"correo": f"t17-{etiqueta}@rumbo.test"},
        ).scalar_one()
        segundo = sesion.execute(
            text(
                "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
                "VALUES ('Segundo operador de prueba', :correo, 'x', 'operador') RETURNING id"
            ),
            {"correo": f"t17-segundo-{etiqueta}@rumbo.test"},
        ).scalar_one()
        linea = sesion.execute(
            text(
                "INSERT INTO linea (canal, nombre, externo_id, es_prueba) "
                "VALUES ('whatsapp', 'Línea ficticia', :externo, true) RETURNING id"
            ),
            {"externo": linea_externa},
        ).scalar_one()
        contacto = sesion.execute(text("INSERT INTO contacto DEFAULT VALUES RETURNING id")).scalar_one()
        sesion.execute(
            text(
                "INSERT INTO contacto_identidad (contacto_id, canal, externo_id) "
                "VALUES (:contacto, 'whatsapp', :etiqueta)"
            ),
            {"contacto": contacto, "etiqueta": etiqueta},
        )
        cid = sesion.execute(
            text(
                "INSERT INTO conversacion (contacto_id, linea_id, operador_id, estado) "
                "VALUES (:contacto, :linea, :operador, 'asignada') RETURNING id"
            ),
            {"contacto": contacto, "linea": linea, "operador": uid},
        ).scalar_one()
    try:
        yield motor, uid, cid, linea_externa, etiqueta, segundo
    finally:
        with Session(motor) as sesion, sesion.begin():
            sesion.execute(text("DELETE FROM mensaje WHERE conversacion_id = :id"), {"id": cid})
            sesion.execute(text("DELETE FROM conversacion_asignacion WHERE conversacion_id = :id"), {"id": cid})
            sesion.execute(text("DELETE FROM conversacion WHERE id = :id"), {"id": cid})
            sesion.execute(text("DELETE FROM contacto_identidad WHERE contacto_id = :id"), {"id": contacto})
            sesion.execute(text("DELETE FROM contacto WHERE id = :id"), {"id": contacto})
            sesion.execute(text("DELETE FROM linea WHERE id = :id"), {"id": linea})
            sesion.execute(text("DELETE FROM usuario WHERE id IN (:a, :b)"), {"a": uid, "b": segundo})


def poner_cookie(cliente, uid, duracion=timedelta(minutes=5)):
    secreto = obtener_config().secreto_sesion.get_secret_value()
    cliente.cookies.clear()
    cliente.cookies.set(COOKIE, crear_token(uid, "operador", datetime.now(UTC), duracion, secreto))


def test_websocket_rechaza_conexion_sin_sesion():
    with TestClient(app) as cliente, pytest.raises(WebSocketDisconnect) as error:
        with cliente.websocket_connect("/ws", headers=ORIGEN):
            pytest.fail("aceptó una conexión sin sesión")
    assert error.value.code == 1008


def test_websocket_rechaza_otro_origen_aunque_la_sesion_sea_valida(bandeja_confirmada):
    _, uid, _, _, _, _ = bandeja_confirmada
    with TestClient(app) as cliente, pytest.raises(WebSocketDisconnect) as error:
        poner_cookie(cliente, uid)
        with cliente.websocket_connect("/ws", headers={"Origin": "https://otro.example.test"}):
            pytest.fail("aceptó un origen distinto")
    assert error.value.code == 1008


def test_avisa_solo_tras_confirmar_y_al_operador_del_entrante(bandeja_confirmada, monkeypatch):
    motor, uid, cid, linea_externa, etiqueta, _ = bandeja_confirmada
    secreto = "firma-sintetica-t17"
    config = obtener_config().model_copy(update={"meta_app_secret": SecretStr(secreto)})
    monkeypatch.setattr(webhook, "obtener_config", lambda: config)

    with ThreadPoolExecutor(max_workers=1) as hilos, TestClient(app) as cliente:
        poner_cookie(cliente, uid)
        with cliente.websocket_connect("/ws", headers=ORIGEN) as socket:
            mensaje = hilos.submit(socket.receive_json)
            with Session(motor) as sesion:
                notificar_entrada(sesion, cid)
                sesion.rollback()
                sesion.execute(
                    text("SELECT pg_notify('rumbo_bandeja', :destino)"), {"destino": f"mensaje_nuevo:{uid + 10000}"}
                )
                sesion.commit()

            with pytest.raises(TimeoutError):
                mensaje.result(timeout=0.25)

            evento = muestras_meta.mensaje(
                f"wamid.T17.{etiqueta}", bsuid=etiqueta, telefono=None, momento=int(datetime.now(UTC).timestamp())
            )
            evento["entry"][0]["changes"][0]["value"]["metadata"]["phone_number_id"] = linea_externa
            cuerpo = json.dumps(evento).encode()
            respuesta = cliente.post(
                "/webhooks/meta", content=cuerpo, headers={"X-Hub-Signature-256": firma_esperada(cuerpo, secreto)}
            )
            assert respuesta.status_code == 200
            assert mensaje.result(timeout=4) == {"tipo": "mensaje_nuevo"}
            bandeja = cliente.get("/bandeja/conversaciones")
            assert bandeja.headers["cache-control"] == "no-store"
            assert bandeja.json()[0]["ultimo_texto"] == "Hola, quiero información"

            with Session(motor) as sesion:
                assert (
                    sesion.execute(
                        text("SELECT count(*) FROM mensaje WHERE conversacion_id = :id"), {"id": cid}
                    ).scalar_one()
                    == 1
                )


def esperar_aviso(hilos, socket, tipo):
    assert hilos.submit(socket.receive_json).result(timeout=4) == {"tipo": tipo}


def test_bandeja_requiere_sesion():
    with TestClient(app) as cliente:
        assert cliente.get("/bandeja/conversaciones").status_code == 401


def test_t19_desconexion_con_conversacion_en_uso_revierte_el_cambio(bandeja_confirmada):
    motor, uid, cid, _, _, _ = bandeja_confirmada
    with Session(motor) as sesion, sesion.begin():
        sesion.execute(text("UPDATE usuario SET estado_disponibilidad = 'disponible' WHERE id = :id"), {"id": uid})
    with TestClient(app) as cliente, ThreadPoolExecutor(max_workers=1) as hilos:
        poner_cookie(cliente, uid)
        with Session(motor) as bloqueada:
            bloqueada.execute(text("SELECT id FROM conversacion WHERE id = :id FOR UPDATE"), {"id": cid})
            solicitud = hilos.submit(cliente.post, "/bandeja/disponibilidad", json={"estado": "desconectado"})
            respuesta = solicitud.result(timeout=5)
            assert respuesta.status_code == 409
            assert "en uso" in respuesta.json()["detail"]
    with Session(motor) as sesion:
        assert (
            sesion.scalar(text("SELECT estado_disponibilidad FROM usuario WHERE id = :id"), {"id": uid}) == "disponible"
        )
        assert (
            sesion.scalar(text("SELECT count(*) FROM usuario_estado_historial WHERE usuario_id = :id"), {"id": uid})
            == 0
        )
        assert sesion.scalar(text("SELECT operador_id FROM conversacion WHERE id = :id"), {"id": cid}) == uid


@pytest.mark.parametrize("rol", ["operador", "administradora"])
def test_t33_dos_tomas_simultaneas_tienen_un_solo_ganador(bandeja_confirmada, rol):
    motor, primero, cid, _, _, segundo = bandeja_confirmada
    ruta = f"/bandeja/conversaciones/{cid}"
    with Session(motor) as sesion, sesion.begin():
        sesion.execute(text("UPDATE conversacion SET estado = 'en_cola', operador_id = NULL WHERE id = :c"), {"c": cid})
        sesion.execute(
            text("UPDATE usuario SET rol = :rol WHERE id IN (:a, :b)"), {"rol": rol, "a": primero, "b": segundo}
        )

    punto_de_partida = Barrier(2, timeout=5)

    def tomar(cliente, revision):
        punto_de_partida.wait()
        return cliente.post(f"{ruta}/tomar", json={"revision": revision})

    with TestClient(app) as a, TestClient(app) as b, ThreadPoolExecutor(max_workers=2) as hilos:
        poner_cookie(a, primero)
        poner_cookie(b, segundo)
        revision_a = a.get(ruta).json()["acciones"]["revision"]
        revision_b = b.get(ruta).json()["acciones"]["revision"]
        assert revision_a == revision_b
        tareas = [hilos.submit(tomar, cliente, rev) for cliente, rev in ((a, revision_a), (b, revision_b))]
        respuestas = [tarea.result(timeout=8) for tarea in tareas]
        assert sorted(r.status_code for r in respuestas) == [204, 409]
        ganador, perdedor = (a, b) if respuestas[0].status_code == 204 else (b, a)
        assert [
            fila["id"] for fila in ganador.get("/bandeja/conversaciones", params={"incluir_cola": True}).json()
        ] == [cid]
        assert perdedor.get("/bandeja/conversaciones", params={"incluir_cola": True}).json() == []
        assert "estado actualizado" in next(r.json()["detail"] for r in respuestas if r.status_code == 409)
        with Session(motor) as sesion:
            assert sesion.execute(
                text("SELECT usuario_id, asignado_por FROM conversacion_asignacion WHERE conversacion_id = :id"),
                {"id": cid},
            ).all() == [((primero, primero) if ganador is a else (segundo, segundo))]


def test_t33_avisos_de_transferencia_cola_y_cierre_tras_commit(bandeja_confirmada, monkeypatch):
    _, primero, cid, _, _, segundo = bandeja_confirmada
    bandeja = "/bandeja/conversaciones"
    ruta = f"{bandeja}/{cid}"
    listo = Event()
    continuar = Event()
    revertir = True
    actualizar = acciones._actualizar_bandejas

    def antes_de_confirmar(*args, **kwargs):
        actualizar(*args, **kwargs)
        listo.set()
        assert continuar.wait(6)
        if revertir:
            raise HTTPException(409, "Reversión de prueba.")

    monkeypatch.setattr(acciones, "_actualizar_bandejas", antes_de_confirmar)
    # Los sockets comparten un servidor, con cookies y lecturas independientes.
    secreto = obtener_config().secreto_sesion.get_secret_value()
    tokens = [
        crear_token(uid, "operador", datetime.now(UTC), timedelta(hours=12), secreto) for uid in (primero, segundo)
    ]
    a, b = ({"Cookie": f"{COOKIE}={token}"} for token in tokens)
    with TestClient(app) as cliente, ThreadPoolExecutor(max_workers=3) as hilos:
        with (
            cliente.websocket_connect("/ws", headers={**ORIGEN, **a}) as anterior,
            cliente.websocket_connect("/ws", headers={**ORIGEN, **b}) as nuevo,
        ):
            aviso_anterior = hilos.submit(anterior.receive_json)
            aviso_nuevo = hilos.submit(nuevo.receive_json)
            rev = cliente.get(ruta, headers=a).json()["acciones"]["revision"]
            datos = {"revision": rev, "destino_id": segundo, "motivo": "Prueba ficticia por socket"}
            solicitud = hilos.submit(cliente.post, f"{ruta}/transferir", headers=a, json=datos)
            try:
                assert listo.wait(4)
                with pytest.raises(TimeoutError):
                    aviso_anterior.result(timeout=0.2)
                with pytest.raises(TimeoutError):
                    aviso_nuevo.result(timeout=0.2)
                assert [fila["id"] for fila in cliente.get(bandeja, headers=a).json()] == [cid]
                assert cliente.get(bandeja, headers=b).json() == []
            finally:
                continuar.set()
            assert solicitud.result(timeout=5).status_code == 409
            with pytest.raises(TimeoutError):
                aviso_anterior.result(timeout=0.2)
            with pytest.raises(TimeoutError):
                aviso_nuevo.result(timeout=0.2)
            assert cliente.get(ruta, headers=a).json()["mensajes"] == []
            revertir = False
            assert cliente.post(f"{ruta}/transferir", headers=a, json=datos).status_code == 204
            assert aviso_anterior.result(timeout=4) == {"tipo": "reasignacion"}
            assert aviso_nuevo.result(timeout=4) == {"tipo": "asignacion"}
            assert cliente.get(bandeja, headers=a).json() == []
            assert [fila["id"] for fila in cliente.get(bandeja, headers=b).json()] == [cid]
            assert cliente.get(ruta, headers=b).json()["mensajes"][0]["texto"] == datos["motivo"]

            rev = cliente.get(ruta, headers=b).json()["acciones"]["revision"]
            assert (
                cliente.post(f"{ruta}/transferir", headers=b, json={"revision": rev, "destino_id": None}).status_code
                == 204
            )
            esperar_aviso(hilos, anterior, "bandeja_actualizada")
            esperar_aviso(hilos, nuevo, "reasignacion")
            esperar_aviso(hilos, nuevo, "bandeja_actualizada")
            assert [fila["id"] for fila in cliente.get(bandeja, headers=a, params={"incluir_cola": True}).json()] == [
                cid
            ]
            assert cliente.get(bandeja, headers=b).json() == []

            rev = cliente.get(ruta, headers=a).json()["acciones"]["revision"]
            assert cliente.post(f"{ruta}/tomar", headers=a, json={"revision": rev}).status_code == 204
            esperar_aviso(hilos, anterior, "asignacion")
            esperar_aviso(hilos, anterior, "bandeja_actualizada")
            esperar_aviso(hilos, nuevo, "bandeja_actualizada")
            assert cliente.get(bandeja, headers=b, params={"incluir_cola": True}).json() == []

            rev = cliente.get(ruta, headers=a).json()["acciones"]["revision"]
            assert (
                cliente.post(f"{ruta}/cerrar", headers=a, json={"revision": rev, "motivo": "duplicada"}).status_code
                == 204
            )
            esperar_aviso(hilos, anterior, "cierre")
            assert cliente.get(bandeja, headers=a).json() == []


def test_asignacion_reasignacion_y_cierre_actualizan_solo_las_bandejas_implicadas(bandeja_confirmada):
    motor, primero, cid, _, _, segundo = bandeja_confirmada
    ahora = datetime(2026, 12, 21, 15, tzinfo=UTC)
    with Session(motor) as sesion, sesion.begin():
        sesion.execute(
            text("UPDATE conversacion SET estado = 'en_cola', operador_id = NULL, abierta_en = :ahora WHERE id = :c"),
            {"c": cid, "ahora": ahora},
        )
        sesion.execute(
            text("UPDATE usuario SET estado_disponibilidad = 'disponible', ultima_senal_en = :ahora WHERE id = :u"),
            {"u": primero, "ahora": ahora},
        )

    with ThreadPoolExecutor(max_workers=2) as hilos, TestClient(app) as cliente:
        poner_cookie(cliente, primero)
        with cliente.websocket_connect("/ws", headers=ORIGEN) as anterior:
            poner_cookie(cliente, segundo)
            with cliente.websocket_connect("/ws", headers=ORIGEN) as nuevo:
                with Session(motor) as sesion:
                    assert asignar_conversacion(sesion, cid, ahora=ahora) == primero
                    aviso = hilos.submit(anterior.receive_json)
                    with pytest.raises(TimeoutError):
                        aviso.result(timeout=0.25)
                    sesion.commit()
                assert aviso.result(timeout=4) == {"tipo": "asignacion"}
                assert cliente.get("/bandeja/conversaciones").json() == []
                poner_cookie(cliente, primero)
                assert [fila["id"] for fila in cliente.get("/bandeja/conversaciones").json()] == [cid]

                with Session(motor) as sesion, sesion.begin():
                    vence = sesion.scalar(
                        text("SELECT primera_respuesta_vence_en FROM conversacion WHERE id = :id"), {"id": cid}
                    )
                    sesion.execute(
                        text(
                            "UPDATE usuario SET estado_disponibilidad = 'disponible', ultima_senal_en = :ahora "
                            "WHERE id IN (:a, :b)"
                        ),
                        {"a": primero, "b": segundo, "ahora": vence},
                    )
                    resumen = procesar_temporizadores(sesion, ahora=vence)
                    assert resumen["vencidas"] == resumen["asignadas"] == 1

                esperar_aviso(hilos, anterior, "reasignacion")
                esperar_aviso(hilos, nuevo, "reasignacion")
                assert cliente.get("/bandeja/conversaciones").json() == []
                poner_cookie(cliente, segundo)
                assert [fila["id"] for fila in cliente.get("/bandeja/conversaciones").json()] == [cid]

                with Session(motor) as sesion:
                    sesion.execute(
                        text(
                            "UPDATE conversacion SET estado = 'esperando_prospecto', ultimo_entrante_en = :ultimo "
                            "WHERE id = :id"
                        ),
                        {"id": cid, "ultimo": vence - timedelta(hours=73)},
                    )
                    assert cerrar_por_inactividad(sesion, ahora=vence) == 1
                    aviso_cierre = hilos.submit(nuevo.receive_json)
                    with pytest.raises(TimeoutError):
                        aviso_cierre.result(timeout=0.25)
                    sesion.commit()

                assert aviso_cierre.result(timeout=4) == {"tipo": "cierre"}
                assert cliente.get("/bandeja/conversaciones").json() == []


def test_chat_refresca_envio_imagen_eco_y_entrega_confirmados(bandeja_confirmada, monkeypatch):
    motor, uid, cid, _, etiqueta, otro = bandeja_confirmada
    linea_externa = str(int(etiqueta, 16))
    ahora = datetime.now(UTC)
    externo = f"wamid.T18.{etiqueta}"
    with Session(motor) as sesion, sesion.begin():
        sesion.execute(
            text("UPDATE linea SET externo_id = :l WHERE id = (SELECT linea_id FROM conversacion WHERE id = :c)"),
            {"l": linea_externa, "c": cid},
        )
        sesion.execute(
            text(
                "UPDATE contacto SET telefono_e164 = '+59170000018' "
                "WHERE id = (SELECT contacto_id FROM conversacion WHERE id = :c)"
            ),
            {"c": cid},
        )
        sesion.execute(text("UPDATE conversacion SET ultimo_entrante_en = :t WHERE id = :c"), {"t": ahora, "c": cid})

    config = obtener_config().model_copy(update={"meta_whatsapp_token": SecretStr("token-ficticio-t18")})
    monkeypatch.setattr(envio, "obtener_config", lambda: config)
    png = b"\x89PNG\r\n\x1a\ncontenido-sintetico"
    llamadas = []

    def meta_simulada(url, **argumentos):
        llamadas.append(url.rsplit("/", maxsplit=1)[-1])
        if url.endswith("/media"):
            assert argumentos["files"]["file"] == ("adjunto.png", png, "image/png")
            return httpx.Response(200, json={"id": "42"})
        assert argumentos["json"]["image"] == {"id": "42", "caption": "Imagen ficticia"}
        return httpx.Response(200, json={"messages": [{"id": externo}]})

    monkeypatch.setattr(envio.meta.httpx, "post", meta_simulada)
    ruta = f"/bandeja/conversaciones/{cid}"
    imagen = {
        "tipo": "imagen",
        "texto": "Imagen ficticia",
        "imagen_mime": "image/png",
        "imagen_base64": b64encode(png).decode("ascii"),
    }
    with ThreadPoolExecutor(max_workers=2) as hilos, TestClient(app) as cliente:
        poner_cookie(cliente, otro)
        with cliente.websocket_connect("/ws", headers=ORIGEN) as ajeno:
            aviso_ajeno = hilos.submit(ajeno.receive_json)
            try:
                assert cliente.post(ruta + "/mensajes", json=imagen).status_code == 403
                poner_cookie(cliente, uid)
                with cliente.websocket_connect("/ws", headers=ORIGEN) as socket:
                    invalida = {**imagen, "imagen_base64": "AAAA"}
                    assert cliente.post(ruta + "/mensajes", json=invalida).status_code == 422
                    assert llamadas == []
                    assert cliente.post(ruta + "/mensajes", json=imagen).status_code == 201
                    esperar_aviso(hilos, socket, "chat_actualizado")
                    assert llamadas == ["media", "messages"]
                    assert cliente.get(ruta).json()["mensajes"][0]["estado_entrega"] == "enviado"

                    with Session(motor) as sesion:
                        entrega = EstadoEntrega(linea_externa, externo, "entregado", ahora + timedelta(seconds=1))
                        assert procesar(sesion, Lectura(estados=[entrega])) == {"estado_guardado": 1}
                    esperar_aviso(hilos, socket, "chat_actualizado")
                    assert cliente.get(ruta).json()["mensajes"][0]["estado_entrega"] == "entregado"

                    eco = EcoApp(
                        linea_externa,
                        etiqueta,
                        None,
                        f"wamid.eco.{etiqueta}",
                        ahora + timedelta(seconds=2),
                        "texto",
                        "Eco ficticio",
                        {},
                    )
                    with Session(motor) as sesion:
                        assert procesar(sesion, Lectura(ecos=[eco])) == {"eco_guardado": 1}
                    esperar_aviso(hilos, socket, "chat_actualizado")
                    assert any(m["autor_tipo"] == "app" for m in cliente.get(ruta).json()["mensajes"])
                with pytest.raises(TimeoutError):
                    aviso_ajeno.result(timeout=0.2)
            finally:
                # Desbloquear el lector aun cuando falle una aserción previa.
                with Session(motor) as sesion, sesion.begin():
                    sesion.execute(
                        text("SELECT pg_notify('rumbo_bandeja', :destino)"), {"destino": f"mensaje_nuevo:{otro}"}
                    )
                aviso_ajeno.result(timeout=4)


def test_chat_puede_reconectar_con_cookie_renovada_y_vence_sin_ella(bandeja_confirmada):
    motor, uid, cid, _, _, _ = bandeja_confirmada
    ruta = f"/bandeja/conversaciones/{cid}"
    with ThreadPoolExecutor(max_workers=1) as hilos, TestClient(app) as cliente:
        poner_cookie(cliente, uid, timedelta(seconds=2))
        with cliente.websocket_connect("/ws", headers=ORIGEN) as socket:
            with pytest.raises(WebSocketDisconnect) as error:
                hilos.submit(socket.receive_json).result(timeout=4)
            assert error.value.code == 1008
        assert cliente.get(ruta).status_code == 401

        with Session(motor) as sesion, sesion.begin():
            sesion.execute(
                text(
                    "INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto) "
                    "VALUES (:c, 'entrante', 'prospecto', 'Durante la desconexión')"
                ),
                {"c": cid},
            )
            notificar_entrada(sesion, cid)

        poner_cookie(cliente, uid)
        with cliente.websocket_connect("/ws", headers=ORIGEN):
            assert cliente.get(ruta).json()["mensajes"][0]["texto"] == "Durante la desconexión"
