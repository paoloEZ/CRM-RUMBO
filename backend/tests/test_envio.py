"""Envío de WhatsApp con API simulada y PostgreSQL real (T-13)."""

import json
from datetime import UTC, datetime
from functools import partial

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("sqlalchemy")

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic import SecretStr  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.canales.meta import webhook  # noqa: E402
from app.canales.meta.eventos import leer  # noqa: E402
from app.canales.meta.firma import firma_esperada  # noqa: E402
from app.main import aplicacion, app  # noqa: E402
from app.modulos.bandeja import envio, mensajes  # noqa: E402
from app.modulos.bandeja.asignacion import asignar_siguiente  # noqa: E402
from app.modulos.bandeja.recepcion import procesar  # noqa: E402
from app.nucleo.autenticacion import UsuarioActual, usuario_actual  # noqa: E402
from app.nucleo.bd import obtener_sesion  # noqa: E402
from app.nucleo.config import obtener_config  # noqa: E402
from tests import muestras_meta as M  # noqa: E402

SECRETO = "firma-sintetica-de-prueba"
WAMID = "wamid.envio.ficticio"
ID_CONVERSACION = "(SELECT conversacion_id FROM mensaje WHERE externo_id = 'wamid.in.ficticio')"


@pytest.fixture
def caso(sesion, monkeypatch):
    sede = sesion.execute(text("SELECT id FROM sede ORDER BY id LIMIT 1")).scalar_one()
    sesion.execute(
        text("INSERT INTO linea (canal, nombre, externo_id, sede_id) VALUES ('whatsapp', 'Prueba', :e, :s)"),
        {"e": M.LINEA, "s": sede},
    )
    usuario_id = sesion.execute(
        text(
            "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Operador Prueba', 'envio@rumbo.test', 'x', 'operador') RETURNING id"
        )
    ).scalar_one()
    usuario = UsuarioActual(usuario_id, "Operador Prueba", "envio@rumbo.test", "operador")
    procesar(sesion, leer(M.mensaje("wamid.in.ficticio", telefono=None, momento=int(datetime.now(UTC).timestamp()))))
    cid = sesion.execute(
        text(
            "UPDATE conversacion SET operador_id = :u, estado = 'en_atencion' "
            f"WHERE id = {ID_CONVERSACION} RETURNING id"
        ),
        {"u": usuario.id},
    ).scalar_one()

    config = obtener_config().model_copy(
        update={"meta_whatsapp_token": SecretStr("token-sintetico"), "meta_app_secret": SecretStr(SECRETO)}
    )
    monkeypatch.setattr(envio, "obtener_config", lambda: config)
    monkeypatch.setattr(webhook, "obtener_config", lambda: config)
    monkeypatch.setitem(aplicacion.dependency_overrides, obtener_sesion, lambda: sesion)
    monkeypatch.setitem(aplicacion.dependency_overrides, usuario_actual, lambda: usuario)

    llamadas = []

    def post(url, **opciones):
        llamadas.append((url, opciones["json"]))
        return httpx.Response(200, json={"messages": [{"id": WAMID}]})

    monkeypatch.setattr(envio.meta.httpx, "post", post)
    with TestClient(app) as cliente:
        yield cliente, f"/bandeja/conversaciones/{cid}/mensajes", llamadas


def _salida(sesion):
    return (
        sesion.execute(
            text(f"SELECT * FROM mensaje WHERE direccion = 'saliente' AND conversacion_id = {ID_CONVERSACION}")
        )
        .mappings()
        .one()
    )


def _estado(cliente, estado, momento, *, linea=M.LINEA, wamid=WAMID, errores=None):
    evento = M.estado(wamid)
    valor = evento["entry"][0]["changes"][0]["value"]
    valor["metadata"]["phone_number_id"] = linea
    valor["statuses"][0].update({"status": estado, "timestamp": str(momento), "errors": errores})
    cuerpo = json.dumps(evento).encode()
    return cliente.post(
        "/webhooks/meta",
        content=cuerpo,
        headers={"X-Hub-Signature-256": firma_esperada(cuerpo, SECRETO), "Content-Type": "application/json"},
    )


@pytest.mark.parametrize(
    ("es_prueba", "telefono", "destino"),
    [
        (True, "59170000001", {"to": "59170000001"}),
        (True, None, {"recipient": "BO.PRUEBA0000000001"}),
        (False, "59170000001", {"recipient": "BO.PRUEBA0000000001"}),
    ],
)
def test_destinatario_segun_linea_y_telefono_del_webhook(caso, sesion, es_prueba, telefono, destino):
    cliente, ruta, llamadas = caso
    sesion.execute(
        text("UPDATE linea SET es_prueba = :es_prueba WHERE canal = 'whatsapp' AND externo_id = :linea"),
        {"es_prueba": es_prueba, "linea": M.LINEA},
    )
    if telefono:
        sesion.execute(
            text(
                "UPDATE mensaje SET payload = payload || jsonb_build_object('from', CAST(:telefono AS text)) "
                "WHERE externo_id = 'wamid.in.ficticio'"
            ),
            {"telefono": telefono},
        )
    assert cliente.post(ruta, json={"tipo": "texto", "texto": "Respuesta de prueba"}).status_code == 201
    _, cuerpo = llamadas[0]
    assert {campo: cuerpo[campo] for campo in ("to", "recipient") if campo in cuerpo} == destino


def test_envia_texto_a_un_bsuid_sin_telefono(caso, sesion):
    cliente, ruta, llamadas = caso
    respuesta = cliente.post(ruta, json={"tipo": "texto", "texto": "Respuesta de prueba"})
    assert respuesta.status_code == 201
    assert respuesta.json()["estado_entrega"] == "enviado"
    ((url, datos),) = llamadas
    assert url.endswith(f"/{M.LINEA}/messages")
    assert datos["recipient"] == "BO.PRUEBA0000000001" and "to" not in datos
    assert datos["text"] == {"body": "Respuesta de prueba"}

    salida = _salida(sesion)
    assert salida["externo_id"] == WAMID and salida["autor_tipo"] == "operador"
    assert salida["autor_usuario_id"] is not None
    estado, primera, ultimo = sesion.execute(
        text(f"SELECT estado, primera_respuesta_en, ultimo_saliente_en FROM conversacion WHERE id = {ID_CONVERSACION}")
    ).one()
    assert estado == "esperando_prospecto" and primera == ultimo == salida["creado_en"]


def test_respuesta_aceptada_reparte_cola(caso, sesion, monkeypatch):
    cliente, ruta, _ = caso
    ahora = datetime(2026, 12, 21, 15, tzinfo=UTC)
    monkeypatch.setattr(mensajes, "asignar_siguiente", partial(asignar_siguiente, ahora=ahora))
    procesar(
        sesion,
        leer(M.mensaje("wamid.in.cola", bsuid="BO.PRUEBA0000000002", telefono=None, momento=int(ahora.timestamp()))),
    )
    usuario_id = sesion.execute(
        text(
            "UPDATE usuario SET estado_disponibilidad = 'disponible', ultima_senal_en = :ahora, "
            "tope_conversaciones = 1 WHERE email = 'envio@rumbo.test' RETURNING id"
        ),
        {"ahora": ahora},
    ).scalar_one()
    sesion.execute(
        text("INSERT INTO usuario_sede (usuario_id, sede_id) SELECT :u, sede_id FROM linea WHERE externo_id = :l"),
        {"u": usuario_id, "l": M.LINEA},
    )
    assert cliente.post(ruta, json={"tipo": "texto", "texto": "Respuesta con cupo de prueba"}).status_code == 201
    original = sesion.execute(text(f"SELECT estado FROM conversacion WHERE id = {ID_CONVERSACION}")).scalar_one()
    recien_asignada = sesion.execute(
        text(
            "SELECT c.estado, a.usuario_id, a.motivo FROM mensaje m "
            "JOIN conversacion c ON c.id = m.conversacion_id "
            "JOIN conversacion_asignacion a ON a.conversacion_id = c.id WHERE m.externo_id = 'wamid.in.cola'"
        )
    ).one()
    assert original == "esperando_prospecto"
    assert recien_asignada == ("asignada", usuario_id, "rotacion")


@pytest.mark.parametrize(
    ("referencia", "campo", "valor"),
    [
        ({"imagen_meta_id": "100000000000099"}, "id", "100000000000099"),
        ({"imagen_url": "https://example.test/prueba.png"}, "link", "https://example.test/prueba.png"),
    ],
)
def test_envia_imagen_al_telefono_de_un_mensaje_anterior(caso, sesion, referencia, campo, valor):
    cliente, ruta, llamadas = caso
    sesion.execute(
        text(
            "UPDATE mensaje SET payload = (payload - 'from_user_id') || "
            "jsonb_build_object('from', CAST(:telefono AS text)) WHERE externo_id = 'wamid.in.ficticio'"
        ),
        {"telefono": "59170000001"},
    )
    respuesta = cliente.post(ruta, json={"tipo": "imagen", "texto": "Imagen de prueba", **referencia})
    assert respuesta.status_code == 201
    _, datos = llamadas[0]
    assert datos["to"] == "59170000001" and "recipient" not in datos
    assert datos["image"] == {campo: valor, "caption": "Imagen de prueba"}
    m = _salida(sesion)
    assert m["tipo"] == "imagen" and m["payload"]["image"] == datos["image"]


@pytest.mark.parametrize(
    ("situacion", "consulta", "codigo"),
    [
        ("vencida", "UPDATE conversacion SET ultimo_entrante_en = now() - interval '24 hours'", 409),
        ("sin entrante", "UPDATE conversacion SET ultimo_entrante_en = NULL", 409),
        ("ajena", "UPDATE conversacion SET operador_id = NULL, estado = 'en_cola'", 403),
    ],
)
def test_bloquea_antes_de_llamar_a_meta(caso, sesion, situacion, consulta, codigo):
    cliente, ruta, llamadas = caso
    sesion.execute(text(f"{consulta} WHERE id = {ID_CONVERSACION}"))
    assert cliente.post(ruta, json={"tipo": "texto", "texto": "Prueba bloqueada"}).status_code == codigo, situacion
    assert not llamadas
    assert (
        sesion.execute(
            text(f"SELECT count(*) FROM mensaje WHERE direccion = 'saliente' AND conversacion_id = {ID_CONVERSACION}")
        ).scalar_one()
        == 0
    )


@pytest.mark.parametrize(("modo", "estado"), [("rechazo", "fallido"), ("tiempo", "pendiente")])
def test_persiste_un_fallo_sin_marcar_primera_respuesta(caso, sesion, monkeypatch, modo, estado):
    cliente, ruta, _ = caso

    def post(*args, **kwargs):
        if modo == "tiempo":
            raise httpx.ReadTimeout("Detalle que no se publica")
        return httpx.Response(400, json={"error": {"code": 131030, "message": "Detalle que no se publica"}})

    monkeypatch.setattr(envio.meta.httpx, "post", post)
    respuesta = cliente.post(ruta, json={"tipo": "texto", "texto": "Mensaje de prueba"})
    assert respuesta.status_code == 201 and respuesta.json()["estado_entrega"] == estado
    assert "Detalle que no se publica" not in respuesta.text
    if modo == "rechazo":
        assert "lista de la línea de prueba" in respuesta.json()["error_detalle"]
    salida = _salida(sesion)
    assert salida["estado_entrega"] == estado and salida["externo_id"] is None
    assert (
        sesion.execute(text(f"SELECT primera_respuesta_en FROM conversacion WHERE id = {ID_CONVERSACION}")).scalar_one()
        is None
    )


def test_webhook_actualiza_solo_la_linea_y_respeta_el_orden(caso, sesion):
    cliente, ruta, _ = caso
    assert cliente.post(ruta, json={"tipo": "texto", "texto": "Prueba de entrega"}).status_code == 201
    assert _estado(cliente, "delivered", 1765000100, linea="100000000000098").status_code == 200
    assert _salida(sesion)["estado_entrega"] == "enviado"

    assert _estado(cliente, "failed", 1765000200, errores=[{"code": 131026}]).status_code == 200
    assert _salida(sesion)["estado_entrega"] == "fallido"
    assert "131026" in _salida(sesion)["error_detalle"]

    for estado, momento in [("read", 1765000400), ("delivered", 1765000300), ("sent", 1765000100)]:
        assert _estado(cliente, estado, momento).status_code == 200
    salida = _salida(sesion)
    assert salida["estado_entrega"] == "leido"
    assert salida["error_detalle"] is None
    assert salida["entregado_en"] == datetime.fromtimestamp(1765000300, UTC)
    assert salida["leido_en"] == datetime.fromtimestamp(1765000400, UTC)
