"""Webhook de Meta: firma, resumen sin datos personales, filtro del túnel y endpoints."""

import asyncio
import json

import pytest

from app.canales.meta.firma import firma_esperada, firma_valida, resumen
from app.nucleo.tunel import MiddlewareTunel

SECRETO = "secreto-de-la-app"

# Notificación con la forma que envía Meta (datos ficticios)
EVENTO = {
    "object": "whatsapp_business_account",
    "entry": [
        {
            "id": "1234567890",
            "changes": [
                {
                    "field": "messages",
                    "value": {
                        "messaging_product": "whatsapp",
                        "metadata": {"display_phone_number": "15550000000", "phone_number_id": "111"},
                        "contacts": [{"profile": {"name": "Prueba Ficticia"}, "wa_id": "59170000001"}],
                        "messages": [
                            {
                                "from": "59170000001",
                                "id": "wamid.X1",
                                "timestamp": "1765000000",
                                "type": "text",
                                "text": {"body": "Hola, quiero información"},
                            }
                        ],
                    },
                }
            ],
        }
    ],
}


def test_firma_correcta_e_incorrecta():
    cuerpo = json.dumps(EVENTO).encode()
    firma = firma_esperada(cuerpo, SECRETO)
    assert firma.startswith("sha256=")
    assert firma_valida(cuerpo, firma, SECRETO)
    assert firma_valida(cuerpo, firma.upper().replace("SHA256=", "sha256="), SECRETO)  # hex en mayúsculas
    assert not firma_valida(cuerpo + b" ", firma, SECRETO)  # cuerpo alterado
    assert not firma_valida(cuerpo, firma, "otro-secreto")
    assert not firma_valida(cuerpo, None, SECRETO)
    assert not firma_valida(cuerpo, "md5=abc", SECRETO)
    assert not firma_valida(cuerpo, firma, "")


def test_resumen_sin_datos_personales():
    datos = resumen(EVENTO)
    assert datos == {"objeto": "whatsapp_business_account", "campos": ["messages"], "mensajes": 1, "estados": 0}
    texto = json.dumps(datos)
    assert "Hola" not in texto and "59170000001" not in texto and "Ficticia" not in texto


def _pedir(app, ruta, encabezados=()):
    enviados = []

    async def recibir():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def enviar(mensaje):
        enviados.append(mensaje)

    asyncio.run(app({"type": "http", "method": "GET", "path": ruta, "headers": list(encabezados)}, recibir, enviar))
    return enviados[0]["status"]


async def _app_ok(scope, recibir, enviar):
    await enviar({"type": "http.response.start", "status": 200, "headers": []})
    await enviar({"type": "http.response.body", "body": b"ok"})


@pytest.mark.parametrize(
    ("ruta", "por_tunel", "estado"),
    [
        ("/webhooks/meta", True, 200),
        ("/auth/ingresar", True, 404),
        ("/docs", True, 404),
        ("/salud", True, 404),
        ("/auth/ingresar", False, 200),  # desde la red local / el frontend, sin pasar por Cloudflare
        ("/salud", False, 200),
    ],
)
def test_por_el_tunel_solo_pasan_los_webhooks(ruta, por_tunel, estado):
    encabezados = [(b"cf-ray", b"8f00000000-SCL")] if por_tunel else []
    assert _pedir(MiddlewareTunel(_app_ok), ruta, encabezados) == estado


# --- Endpoints (necesitan FastAPI y httpx2: corren en Docker) ---


@pytest.fixture
def cliente(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx2")
    from fastapi.testclient import TestClient

    from app.canales.meta import webhook
    from app.main import app
    from app.nucleo.config import leer_config

    config = leer_config(
        {
            "DATABASE_URL": "postgresql+psycopg://x:y@localhost/crm",
            "SECRETO_SESION": "s",
            "META_APP_SECRET": SECRETO,
            "META_VERIFY_TOKEN": "palabra-de-prueba",
        }
    )
    monkeypatch.setattr(webhook, "obtener_config", lambda: config)
    # Aquí solo se prueba la firma y el túnel; el guardado se prueba en test_recepcion.py
    monkeypatch.setattr(webhook, "procesar", lambda sesion, lectura: {})
    with TestClient(app) as c:
        yield c


def test_verificacion_del_webhook(cliente):
    ok = cliente.get(
        "/webhooks/meta",
        params={"hub.mode": "subscribe", "hub.verify_token": "palabra-de-prueba", "hub.challenge": "12345"},
    )
    assert ok.status_code == 200 and ok.text == "12345"
    mal = cliente.get(
        "/webhooks/meta", params={"hub.mode": "subscribe", "hub.verify_token": "otra", "hub.challenge": "12345"}
    )
    assert mal.status_code == 403


def test_notificacion_firmada_y_sin_firma(cliente):
    cuerpo = json.dumps(EVENTO).encode()
    ok = cliente.post(
        "/webhooks/meta",
        content=cuerpo,
        headers={"X-Hub-Signature-256": firma_esperada(cuerpo, SECRETO), "Content-Type": "application/json"},
    )
    assert ok.status_code == 200 and ok.json() == {"recibido": True}
    sin_firma = cliente.post("/webhooks/meta", content=cuerpo, headers={"Content-Type": "application/json"})
    assert sin_firma.status_code == 401


def test_el_webhook_pasa_por_el_tunel_y_el_login_no(cliente):
    tunel = {"CF-Ray": "8f00000000-SCL"}
    assert cliente.post("/auth/ingresar", json={"email": "a@b.c", "contrasena": "x"}, headers=tunel).status_code == 404
    verif = cliente.get(
        "/webhooks/meta",
        params={"hub.mode": "subscribe", "hub.verify_token": "palabra-de-prueba", "hub.challenge": "7"},
        headers=tunel,
    )
    assert verif.status_code == 200 and verif.text == "7"
