"""Lectura de las notificaciones de Meta (sin base de datos)."""

from datetime import UTC, datetime

from app.canales.meta.eventos import leer
from tests import muestras_meta as M


def test_mensaje_de_texto():
    lectura = leer(M.mensaje("wamid.A1", username="prueba.user"))
    (m,) = lectura.entrantes
    assert (m.linea_externo_id, m.persona_id, m.telefono) == (M.LINEA, "BO.PRUEBA0000000001", "59170000001")
    assert (m.nombre_perfil, m.username, m.tipo, m.texto) == (
        "Prueba Ficticia",
        "prueba.user",
        "texto",
        "Hola, quiero información",
    )
    assert m.momento == datetime.fromtimestamp(1765000000, tz=UTC)
    assert m.anuncio_id is None and not lectura.ecos and not lectura.ignorados


def test_persona_con_username_sin_telefono():
    (m,) = leer(M.mensaje("wamid.A2", telefono=None, username="solo.username")).entrantes
    assert m.persona_id == "BO.PRUEBA0000000001" and m.telefono is None


def test_sin_bsuid_usa_el_telefono():
    evento = M.mensaje("wamid.A3")
    del evento["entry"][0]["changes"][0]["value"]["messages"][0]["from_user_id"]
    (m,) = leer(evento).entrantes
    assert m.persona_id == "59170000001" and m.nombre_perfil == "Prueba Ficticia"


def test_tipos_y_textos():
    casos = [
        ("image", {"id": "m1", "mime_type": "image/jpeg", "caption": "mi certificado"}, "imagen", "mi certificado"),
        ("audio", {"id": "m2", "mime_type": "audio/ogg", "voice": True}, "audio", None),
        ("document", {"id": "m3", "filename": "a.pdf"}, "documento", None),
        (
            "interactive",
            {"type": "button_reply", "button_reply": {"id": "b1", "title": "Sí, quiero"}},
            "interactivo",
            "Sí, quiero",
        ),
        ("button", {"payload": "x", "text": "Más información"}, "interactivo", "Más información"),
        ("location", {"latitude": -17.39, "longitude": -66.15, "name": "Plaza"}, "ubicacion", "Plaza"),
        ("reaction", {"message_id": "wamid.Z", "emoji": "👍"}, "reaccion", "👍"),
        ("unsupported", {}, "otro", None),
    ]
    for i, (tipo, contenido, esperado, texto) in enumerate(casos):
        (m,) = leer(M.mensaje(f"wamid.T{i}", tipo=tipo, contenido=contenido)).entrantes
        assert (m.tipo, m.texto) == (esperado, texto), tipo


def test_anuncio_de_meta():
    referral = {
        "source_type": "ad",
        "source_id": "120200000000000001",
        "source_url": "https://fb.me/x",
        "ctwa_clid": "c1",
    }
    (m,) = leer(M.mensaje("wamid.A4", referral=referral)).entrantes
    assert m.anuncio_id == "120200000000000001"
    (m,) = leer(M.mensaje("wamid.A5", referral={"source_type": "post", "source_id": "9"})).entrantes
    assert m.anuncio_id is None


def test_eco_de_la_app():
    lectura = leer(M.eco("wamid.E1"))
    (e,) = lectura.ecos
    assert (e.persona_id, e.telefono, e.tipo, e.texto) == (
        "BO.PRUEBA0000000001",
        "59170000001",
        "texto",
        "Hola, te escribimos de la universidad",
    )
    assert not lectura.entrantes


def test_ediciones_y_borrados_de_la_app_se_ignoran():
    lectura = leer(M.eco("wamid.E2", tipo="revoke", contenido={"original_message_id": "wamid.E1"}))
    assert not lectura.ecos and lectura.ignorados == {"eco_revoke": 1}


def test_lee_estado_de_entrega():
    (estado,) = leer(M.estado("wamid.S1")).estados
    assert (estado.linea_externo_id, estado.externo_id, estado.estado) == (M.LINEA, "wamid.S1", "entregado")


def test_historial_y_otros_se_cuentan_sin_guardar():
    assert leer(M.historial()).ignorados == {"campo:history": 1}
    assert leer({"object": "page", "entry": []}).ignorados == {"objeto:page": 1}
    assert leer(
        {
            "object": "whatsapp_business_account",
            "entry": [{"changes": [{"field": "messages", "value": {"messages": [{"id": "x"}]}}]}],
        }
    ).ignorados == {"mensaje_incompleto": 1}


def test_marca_de_tiempo_invalida_usa_la_hora_actual():
    (m,) = leer(M.mensaje("wamid.A6", momento="no-es-numero")).entrantes  # type: ignore[arg-type]
    assert abs((m.momento - datetime.now(tz=UTC)).total_seconds()) < 5
