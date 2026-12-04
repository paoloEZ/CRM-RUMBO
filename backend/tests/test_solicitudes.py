"""Middleware de solicitudes probado como ASGI puro, sin servidor ni FastAPI."""

import asyncio
import logging

import pytest

from app.nucleo.logs import id_solicitud_actual
from app.nucleo.solicitudes import MiddlewareSolicitudes


def _scope(ruta="/contactos", encabezados=()):
    return {"type": "http", "method": "GET", "path": ruta, "query_string": b"hub.verify_token=secreto", "headers": list(encabezados)}


def _llamar(app, scope):
    enviados = []

    async def recibir():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def enviar(mensaje):
        enviados.append(mensaje)

    asyncio.run(app(scope, recibir, enviar))
    return enviados


def _app_que_responde(estado, visto=None):
    async def app(scope, recibir, enviar):
        if visto is not None:
            visto.append(id_solicitud_actual.get())
        await enviar({"type": "http.response.start", "status": estado, "headers": []})
        await enviar({"type": "http.response.body", "body": b"{}"})

    return app


def _id_respuesta(enviados):
    encabezados = dict(enviados[0]["headers"])
    return encabezados[b"x-request-id"].decode()


def test_genera_id_y_lo_devuelve(caplog):
    visto = []
    with caplog.at_level(logging.INFO, logger="rumbo.solicitudes"):
        enviados = _llamar(MiddlewareSolicitudes(_app_que_responde(200, visto)), _scope())
    id_solicitud = _id_respuesta(enviados)
    assert len(id_solicitud) == 16
    assert visto == [id_solicitud]  # disponible durante la solicitud
    assert id_solicitud_actual.get() is None  # y limpio al terminar
    datos = caplog.records[-1].datos
    assert datos["estado"] == 200 and datos["metodo"] == "GET" and datos["ruta"] == "/contactos"
    assert "secreto" not in str(datos)  # la query no se registra


def test_respeta_un_id_valido_y_descarta_uno_raro():
    enviados = _llamar(MiddlewareSolicitudes(_app_que_responde(200)), _scope(encabezados=[(b"x-request-id", b"meta-123")]))
    assert _id_respuesta(enviados) == "meta-123"
    enviados = _llamar(MiddlewareSolicitudes(_app_que_responde(200)), _scope(encabezados=[(b"x-request-id", b"<script>")]))
    assert _id_respuesta(enviados) != "<script>"


def test_salud_correcta_no_se_registra_pero_si_su_falla(caplog):
    with caplog.at_level(logging.INFO, logger="rumbo.solicitudes"):
        _llamar(MiddlewareSolicitudes(_app_que_responde(200)), _scope("/salud"))
        assert not caplog.records
        _llamar(MiddlewareSolicitudes(_app_que_responde(503)), _scope("/salud"))
    assert caplog.records[-1].levelno == logging.ERROR


def test_error_despues_de_responder_no_se_relanza(caplog):
    async def app(scope, recibir, enviar):
        await enviar({"type": "http.response.start", "status": 500, "headers": []})
        await enviar({"type": "http.response.body", "body": b"{}"})
        raise RuntimeError("Starlette relanza después de responder")

    with caplog.at_level(logging.INFO, logger="rumbo.solicitudes"):
        enviados = _llamar(MiddlewareSolicitudes(app), _scope())
    assert enviados[0]["status"] == 500
    assert caplog.records[-1].datos["estado"] == 500


def test_error_antes_de_responder_se_relanza():
    async def app(scope, recibir, enviar):
        raise RuntimeError("sin respuesta")

    with pytest.raises(RuntimeError):
        _llamar(MiddlewareSolicitudes(app), _scope())


def test_otros_tipos_pasan_sin_tocar():
    vistos = []

    async def app(scope, recibir, enviar):
        vistos.append(scope["type"])

    asyncio.run(MiddlewareSolicitudes(app)({"type": "lifespan"}, None, None))
    assert vistos == ["lifespan"]
