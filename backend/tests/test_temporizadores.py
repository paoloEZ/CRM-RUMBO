"""Cierre de conversaciones por inactividad con PostgreSQL real (T-16)."""

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("sqlalchemy")

from sqlalchemy import text  # noqa: E402

from app.modulos.bandeja.temporizadores import cerrar_por_inactividad  # noqa: E402

AHORA = datetime(2026, 12, 21, 15, tzinfo=UTC)


@pytest.fixture
def escenario(sesion):
    linea = sesion.execute(
        text(
            "INSERT INTO linea (canal, nombre, externo_id, es_prueba) "
            "VALUES ('whatsapp', 'Línea de prueba', 'T16-cierre', true) RETURNING id"
        )
    ).scalar_one()
    operador = sesion.execute(
        text(
            "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Funcionario de prueba', 't16-cierre@rumbo.test', 'x', 'operador') RETURNING id"
        )
    ).scalar_one()
    periodo = sesion.execute(text("SELECT id FROM periodo ORDER BY id LIMIT 1")).scalar_one()
    return linea, operador, periodo


def esperar(sesion, escenario, antiguedad, *, estado="esperando_prospecto", etapa=None):
    linea, operador, periodo = escenario
    contacto = sesion.execute(text("INSERT INTO contacto DEFAULT VALUES RETURNING id")).scalar_one()
    lead = None
    if etapa:
        lead = sesion.execute(
            text("INSERT INTO lead (contacto_id, periodo_id, etapa) VALUES (:c, :p, :e) RETURNING id"),
            {"c": contacto, "p": periodo, "e": etapa},
        ).scalar_one()
    ultimo = AHORA - antiguedad
    cid = sesion.execute(
        text(
            "INSERT INTO conversacion (contacto_id, linea_id, lead_id, operador_id, estado, "
            "abierta_en, asignada_en, ultimo_entrante_en) "
            "VALUES (:c, :l, :lead, :u, :e, :momento, :momento, :momento) RETURNING id"
        ),
        {"c": contacto, "l": linea, "lead": lead, "u": operador, "e": estado, "momento": ultimo},
    ).scalar_one()
    sesion.execute(
        text(
            "INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo, inicio) "
            "VALUES (:c, :u, 'rotacion', :momento)"
        ),
        {"c": cid, "u": operador, "momento": ultimo},
    )
    return cid, lead


def estado_de(sesion, cid):
    return sesion.execute(
        text("SELECT estado, motivo_cierre, cerrada_en, cerrada_por, operador_id FROM conversacion WHERE id = :id"),
        {"id": cid},
    ).one()


def test_cierra_al_cumplirse_72_horas_y_registra_los_dos_historiales(sesion, escenario):
    cerrada, lead = esperar(sesion, escenario, timedelta(hours=72), etapa="en_seguimiento")
    reciente, _ = esperar(sesion, escenario, timedelta(hours=72, seconds=-1))
    asignada, _ = esperar(sesion, escenario, timedelta(hours=80), estado="asignada")

    assert cerrar_por_inactividad(sesion, ahora=AHORA) == 1
    assert estado_de(sesion, cerrada) == ("cerrada", "sin_respuesta", AHORA, None, escenario[1])
    assert estado_de(sesion, reciente).estado == "esperando_prospecto"
    assert estado_de(sesion, asignada).estado == "asignada"
    assert sesion.execute(
        text("SELECT fin, motivo_fin FROM conversacion_asignacion WHERE conversacion_id = :c"), {"c": cerrada}
    ).one() == (AHORA, "cierre")
    assert sesion.execute(text("SELECT etapa, etapa_cambiada_en FROM lead WHERE id = :id"), {"id": lead}).one() == (
        "en_espera",
        AHORA,
    )

    assert cerrar_por_inactividad(sesion, ahora=AHORA) == 0
    assert sesion.execute(
        text("SELECT etapa_anterior, etapa_nueva, origen FROM lead_etapa_historial WHERE lead_id = :id"),
        {"id": lead},
    ).all() == [("en_seguimiento", "en_espera", "sistema")]


def test_respeta_el_parametro_y_conserva_un_lead_que_ya_esta_en_espera(sesion, escenario):
    sesion.execute(text("UPDATE parametro SET valor = '1' WHERE clave = 'cierre.inactividad_horas'"))
    vencida, lead = esperar(sesion, escenario, timedelta(hours=2), etapa="en_espera")
    reciente, _ = esperar(sesion, escenario, timedelta(minutes=59))

    assert cerrar_por_inactividad(sesion, ahora=AHORA) == 1
    assert estado_de(sesion, vencida).estado == "cerrada"
    assert estado_de(sesion, reciente).estado == "esperando_prospecto"
    assert (
        sesion.execute(text("SELECT count(*) FROM lead_etapa_historial WHERE lead_id = :id"), {"id": lead}).scalar_one()
        == 0
    )


def test_un_intervalo_fuera_del_calendario_deja_la_conversacion_en_espera(sesion, escenario):
    sesion.execute(text("UPDATE parametro SET valor = '2147483647' WHERE clave = 'cierre.inactividad_horas'"))
    pendiente, _ = esperar(sesion, escenario, timedelta(days=30))

    assert cerrar_por_inactividad(sesion, ahora=AHORA) == 0
    assert estado_de(sesion, pendiente).estado == "esperando_prospecto"
