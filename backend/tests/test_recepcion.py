"""Recepción de mensajes de WhatsApp contra la base real (T-12).

Cada prueba corre en una transacción que se deshace al final (fixture `sesion`
en conftest.py). Necesitan la base: corren en Docker.
"""

import json
from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("sqlalchemy")

from sqlalchemy import text  # noqa: E402

from app.canales.meta.eventos import leer  # noqa: E402
from app.modulos.bandeja.recepcion import procesar  # noqa: E402
from tests import muestras_meta as M  # noqa: E402

T0 = 1765000000


@pytest.fixture
def linea(sesion):
    sede = sesion.execute(text("SELECT id FROM sede ORDER BY id LIMIT 1")).scalar_one()
    return sesion.execute(
        text(
            "INSERT INTO linea (canal, nombre, externo_id, sede_id, es_prueba) "
            "VALUES ('whatsapp', 'Línea de prueba', :e, :s, true) RETURNING id"
        ),
        {"e": M.LINEA, "s": sede},
    ).scalar_one()


@pytest.fixture
def operador(sesion):
    return sesion.execute(
        text(
            "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Operador Prueba', 'op.recepcion@rumbo.test', 'x', 'operador') RETURNING id"
        )
    ).scalar_one()


def recibir(sesion, *eventos):
    resumen: dict[str, int] = {}
    for evento in eventos:
        for clave, valor in procesar(sesion, leer(evento)).items():
            resumen[clave] = resumen.get(clave, 0) + valor
    return resumen


def uno(sesion, sql, **parametros):
    return sesion.execute(text(sql), parametros).mappings().one()


def cuenta(sesion, tabla, condicion="true", **parametros):
    return sesion.execute(text(f"SELECT count(*) FROM {tabla} WHERE {condicion}"), parametros).scalar_one()


def conversacion(sesion, wamid):
    return uno(
        sesion,
        "SELECT c.* FROM conversacion c JOIN mensaje m ON m.conversacion_id = c.id WHERE m.externo_id = :w",
        w=wamid,
    )


def test_primer_mensaje_crea_contacto_identidad_y_conversacion_en_cola(sesion, linea):
    assert recibir(sesion, M.mensaje("wamid.R1")) == {"entrante_guardado": 1, "conversaciones_nuevas": 1}
    m = uno(sesion, "SELECT * FROM mensaje WHERE externo_id = 'wamid.R1'")
    assert (m["direccion"], m["autor_tipo"], m["tipo"], m["texto"], m["estado_entrega"]) == (
        "entrante",
        "prospecto",
        "texto",
        "Hola, quiero información",
        "recibido",
    )
    assert m["creado_en"] == datetime.fromtimestamp(T0, tz=UTC)
    assert m["payload"]["id"] == "wamid.R1"
    c = conversacion(sesion, "wamid.R1")
    assert (c["estado"], c["linea_id"], c["operador_id"]) == ("en_cola", linea, None)
    assert c["ultimo_entrante_en"] == datetime.fromtimestamp(T0, tz=UTC)
    contacto = uno(sesion, "SELECT * FROM contacto WHERE id = :id", id=c["contacto_id"])
    assert contacto["telefono_e164"] == "+59170000001"
    assert contacto["nombre"] is None  # el nombre de perfil nunca completa la ficha (RN-31)
    identidad = uno(sesion, "SELECT * FROM contacto_identidad WHERE contacto_id = :id", id=c["contacto_id"])
    assert (identidad["canal"], identidad["externo_id"], identidad["nombre_perfil"]) == (
        "whatsapp",
        "BO.PRUEBA0000000001",
        "Prueba Ficticia",
    )


def test_mensaje_repetido_se_guarda_una_vez(sesion, linea):
    recibir(sesion, M.mensaje("wamid.R2"))
    assert recibir(sesion, M.mensaje("wamid.R2")) == {"entrante_duplicado": 1}
    assert cuenta(sesion, "mensaje", "externo_id = 'wamid.R2'") == 1


def test_mensajes_seguidos_van_a_la_misma_conversacion(sesion, linea):
    recibir(
        sesion,
        M.mensaje("wamid.R3", momento=T0),
        M.mensaje("wamid.R4", "¿Qué carreras tienen?", momento=T0 + 30, nombre="Nombre Nuevo"),
    )
    assert conversacion(sesion, "wamid.R3")["id"] == conversacion(sesion, "wamid.R4")["id"]
    assert cuenta(sesion, "contacto_identidad", "externo_id = 'BO.PRUEBA0000000001'") == 1
    assert (
        uno(sesion, "SELECT nombre_perfil FROM contacto_identidad WHERE externo_id = 'BO.PRUEBA0000000001'")[
            "nombre_perfil"
        ]
        == "Nombre Nuevo"
    )
    assert conversacion(sesion, "wamid.R4")["ultimo_entrante_en"] == datetime.fromtimestamp(T0 + 30, tz=UTC)


def test_cada_linea_tiene_su_conversacion(sesion, linea):
    sede = sesion.execute(text("SELECT id FROM sede ORDER BY id DESC LIMIT 1")).scalar_one()
    sesion.execute(
        text(
            "INSERT INTO linea (canal, nombre, externo_id, sede_id) "
            "VALUES ('whatsapp', 'Otra línea', '100000000000002', :s)"
        ),
        {"s": sede},
    )
    otra = M.mensaje("wamid.R5")
    otra["entry"][0]["changes"][0]["value"]["metadata"]["phone_number_id"] = "100000000000002"
    recibir(sesion, M.mensaje("wamid.R6"), otra)
    a, b = conversacion(sesion, "wamid.R6"), conversacion(sesion, "wamid.R5")
    assert a["contacto_id"] == b["contacto_id"] and a["id"] != b["id"]


def test_persona_sin_telefono_y_despues_con_telefono(sesion, linea):
    recibir(sesion, M.mensaje("wamid.R7", telefono=None, username="solo.username"))
    contacto_id = conversacion(sesion, "wamid.R7")["contacto_id"]
    assert uno(sesion, "SELECT telefono_e164 FROM contacto WHERE id = :id", id=contacto_id)["telefono_e164"] is None
    assert (
        uno(sesion, "SELECT username FROM contacto_identidad WHERE contacto_id = :id", id=contacto_id)["username"]
        == "solo.username"
    )
    recibir(sesion, M.mensaje("wamid.R8", telefono="59170000001", momento=T0 + 60))
    assert (
        uno(sesion, "SELECT telefono_e164 FROM contacto WHERE id = :id", id=contacto_id)["telefono_e164"]
        == "+59170000001"
    )


def test_se_une_al_contacto_importado_con_el_mismo_telefono(sesion, linea):
    importado = sesion.execute(
        text("INSERT INTO contacto (nombre, telefono_e164) VALUES ('Contacto Importado', '+59170000001') RETURNING id")
    ).scalar_one()
    recibir(sesion, M.mensaje("wamid.R9"))
    assert conversacion(sesion, "wamid.R9")["contacto_id"] == importado
    assert uno(sesion, "SELECT nombre FROM contacto WHERE id = :id", id=importado)["nombre"] == "Contacto Importado"
    assert cuenta(sesion, "contacto", "telefono_e164 = '+59170000001'") == 1


def test_contacto_fusionado_usa_el_que_quedo(sesion, linea):
    recibir(sesion, M.mensaje("wamid.R10"))
    viejo = conversacion(sesion, "wamid.R10")
    sesion.execute(
        text(
            "UPDATE conversacion SET estado = 'cerrada', cerrada_en = now(), motivo_cierre = 'duplicada' WHERE id = :id"
        ),
        {"id": viejo["id"]},
    )
    nuevo = sesion.execute(
        text("INSERT INTO contacto (nombre) VALUES ('Contacto que quedó') RETURNING id")
    ).scalar_one()
    sesion.execute(
        text("UPDATE contacto SET fusionado_en_id = :n WHERE id = :v"), {"n": nuevo, "v": viejo["contacto_id"]}
    )
    recibir(sesion, M.mensaje("wamid.R11", momento=T0 + 60))
    assert conversacion(sesion, "wamid.R11")["contacto_id"] == nuevo


def test_conversacion_cerrada_y_mensaje_nuevo_abre_otra(sesion, linea):
    recibir(sesion, M.mensaje("wamid.R12"))
    vieja = conversacion(sesion, "wamid.R12")["id"]
    sesion.execute(
        text(
            "UPDATE conversacion SET estado = 'cerrada', cerrada_en = now(), motivo_cierre = 'resuelta' WHERE id = :id"
        ),
        {"id": vieja},
    )
    assert recibir(sesion, M.mensaje("wamid.R13", momento=T0 + 3600)) == {
        "entrante_guardado": 1,
        "conversaciones_nuevas": 1,
    }
    nueva = conversacion(sesion, "wamid.R13")
    assert nueva["id"] != vieja and nueva["estado"] == "en_cola"
    # un reintento tardío del mensaje viejo no abre nada
    assert recibir(sesion, M.mensaje("wamid.R12")) == {"entrante_duplicado": 1}


def _asignar(sesion, conversacion_id, operador, estado="asignada"):
    sesion.execute(
        text("UPDATE conversacion SET estado = :e, operador_id = :o, asignada_en = to_timestamp(:t) WHERE id = :id"),
        {"e": estado, "o": operador, "t": T0 + 1, "id": conversacion_id},
    )


def test_prospecto_que_vuelve_a_escribir_pasa_a_en_atencion(sesion, linea, operador):
    recibir(sesion, M.mensaje("wamid.R14"))
    c = conversacion(sesion, "wamid.R14")["id"]
    _asignar(sesion, c, operador, "esperando_prospecto")
    sesion.execute(text("UPDATE usuario SET estado_disponibilidad = 'disponible' WHERE id = :id"), {"id": operador})
    sesion.execute(
        text("UPDATE conversacion SET ultimo_saliente_en = to_timestamp(:t) WHERE id = :id"), {"t": T0 + 10, "id": c}
    )
    recibir(sesion, M.mensaje("wamid.R15", momento=T0 + 20))
    assert conversacion(sesion, "wamid.R15")["estado"] == "en_atencion"


def test_mensaje_que_llega_tarde_no_cambia_el_estado(sesion, linea, operador):
    recibir(sesion, M.mensaje("wamid.R16"))
    c = conversacion(sesion, "wamid.R16")["id"]
    _asignar(sesion, c, operador, "esperando_prospecto")
    sesion.execute(
        text("UPDATE conversacion SET ultimo_saliente_en = to_timestamp(:t) WHERE id = :id"), {"t": T0 + 100, "id": c}
    )
    recibir(sesion, M.mensaje("wamid.R17", momento=T0 + 50))  # escrito antes de la respuesta, llegó después
    fila = conversacion(sesion, "wamid.R17")
    assert fila["estado"] == "esperando_prospecto"
    assert fila["ultimo_entrante_en"] == datetime.fromtimestamp(T0 + 50, tz=UTC)


def test_respuesta_desde_la_app_cuenta_como_respuesta_humana(sesion, linea, operador):
    recibir(sesion, M.mensaje("wamid.R18"))
    c = conversacion(sesion, "wamid.R18")["id"]
    _asignar(sesion, c, operador)
    assert recibir(sesion, M.eco("wamid.E10", momento=T0 + 100)) == {"eco_guardado": 1}
    m = uno(sesion, "SELECT * FROM mensaje WHERE externo_id = 'wamid.E10'")
    assert (m["direccion"], m["autor_tipo"], m["autor_usuario_id"], m["estado_entrega"], m["conversacion_id"]) == (
        "saliente",
        "app",
        None,
        "enviado",
        c,
    )
    fila = conversacion(sesion, "wamid.E10")
    assert fila["estado"] == "esperando_prospecto"
    assert fila["primera_respuesta_en"] == fila["ultimo_saliente_en"] == datetime.fromtimestamp(T0 + 100, tz=UTC)
    assert fila["ultimo_entrante_en"] == datetime.fromtimestamp(T0, tz=UTC)  # el eco no abre la ventana de 24 h
    assert recibir(sesion, M.eco("wamid.E10", momento=T0 + 100)) == {"eco_duplicado": 1}


def test_respuesta_desde_la_app_con_la_conversacion_en_cola(sesion, linea):
    recibir(sesion, M.mensaje("wamid.R19"))
    recibir(sesion, M.eco("wamid.E11", momento=T0 + 100))
    fila = conversacion(sesion, "wamid.E11")
    assert (fila["estado"], fila["primera_respuesta_en"]) == ("en_cola", None)
    assert fila["ultimo_saliente_en"] == datetime.fromtimestamp(T0 + 100, tz=UTC)


def test_eco_a_quien_nunca_escribio_se_ignora(sesion, linea):
    assert recibir(sesion, M.eco("wamid.E12", bsuid="BO.PRUEBA0000000099", telefono="59170000099")) == {
        "eco_sin_conversacion": 1
    }
    assert cuenta(sesion, "mensaje", "externo_id = 'wamid.E12'") == 0
    assert cuenta(sesion, "contacto", "telefono_e164 = '+59170000099'") == 0


def test_eco_con_la_conversacion_cerrada_va_a_la_ultima(sesion, linea):
    recibir(sesion, M.mensaje("wamid.R20"))
    c = conversacion(sesion, "wamid.R20")["id"]
    sesion.execute(
        text(
            "UPDATE conversacion SET estado = 'cerrada', cerrada_en = now(), motivo_cierre = 'resuelta' WHERE id = :id"
        ),
        {"id": c},
    )
    recibir(sesion, M.eco("wamid.E13", momento=T0 + 7200))
    fila = conversacion(sesion, "wamid.E13")
    assert (fila["id"], fila["estado"]) == (c, "cerrada")


def test_linea_no_registrada_se_ignora(sesion):
    assert recibir(sesion, M.mensaje("wamid.R21")) == {"entrante_sin_linea": 1}
    assert cuenta(sesion, "mensaje", "externo_id = 'wamid.R21'") == 0


def test_anuncio_queda_en_la_conversacion(sesion, linea):
    recibir(sesion, M.mensaje("wamid.R22", referral={"source_type": "ad", "source_id": "120200000000000001"}))
    assert conversacion(sesion, "wamid.R22")["referral_anuncio_id"] == "120200000000000001"


def test_historial_y_estados_no_se_guardan(sesion, linea):
    antes = cuenta(sesion, "mensaje")
    assert recibir(sesion, M.historial(), M.estado("wamid.X")) == {"ignorado_campo:history": 1, "estado_sin_mensaje": 1}
    assert cuenta(sesion, "mensaje") == antes


def test_webhook_de_punta_a_punta(sesion, linea, monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx2")
    from fastapi.testclient import TestClient

    from app.canales.meta import webhook
    from app.canales.meta.firma import firma_esperada
    from app.main import aplicacion, app
    from app.nucleo.bd import obtener_sesion
    from app.nucleo.config import obtener_config

    config = obtener_config().model_copy(
        update={"meta_app_secret": __import__("pydantic").SecretStr("secreto-de-prueba")}
    )
    monkeypatch.setattr(webhook, "obtener_config", lambda: config)
    aplicacion.dependency_overrides[obtener_sesion] = lambda: sesion
    try:
        with TestClient(app) as cliente:
            for evento in (
                M.mensaje("wamid.R30", momento=int((datetime.now(tz=UTC) - timedelta(minutes=1)).timestamp())),
                M.eco("wamid.E30"),
            ):
                cuerpo = json.dumps(evento).encode()
                r = cliente.post(
                    "/webhooks/meta",
                    content=cuerpo,
                    headers={
                        "X-Hub-Signature-256": firma_esperada(cuerpo, "secreto-de-prueba"),
                        "Content-Type": "application/json",
                    },
                )
                assert r.status_code == 200
    finally:
        aplicacion.dependency_overrides.clear()
    assert cuenta(sesion, "mensaje", "externo_id IN ('wamid.R30', 'wamid.E30')") == 2
