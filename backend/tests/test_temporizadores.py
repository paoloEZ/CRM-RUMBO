"""Cierre de conversaciones por inactividad con PostgreSQL real (T-16)."""

from datetime import UTC, datetime, timedelta
from threading import Event

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("fastapi")
pytest.importorskip("httpx2")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.main import crear_aplicacion  # noqa: E402
from app.modulos.bandeja import temporizadores  # noqa: E402
from app.modulos.bandeja.asignacion import asignar_conversacion, asignar_siguiente  # noqa: E402
from app.modulos.bandeja.horario import vencimiento_en_horario  # noqa: E402
from app.modulos.bandeja.temporizadores import cerrar_por_inactividad, procesar_temporizadores  # noqa: E402
from app.nucleo.config import obtener_config  # noqa: E402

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


def hacer_disponible(sesion, operador_id, ahora):
    sesion.execute(
        text(
            "UPDATE usuario SET estado_disponibilidad = 'disponible', ultima_senal_en = :ahora, "
            "tope_conversaciones = 1 WHERE id = :u"
        ),
        {"u": operador_id, "ahora": ahora},
    )


def encolar(sesion, linea, *, abierta=AHORA, prioridad=0):
    contacto = sesion.execute(text("INSERT INTO contacto DEFAULT VALUES RETURNING id")).scalar_one()
    return sesion.execute(
        text(
            "INSERT INTO conversacion (contacto_id, linea_id, abierta_en, prioridad) "
            "VALUES (:c, :l, :abierta, :p) RETURNING id"
        ),
        {"c": contacto, "l": linea, "abierta": abierta, "p": prioridad},
    ).scalar_one()


def asignacion_de(sesion, cid):
    return sesion.execute(
        text(
            "SELECT estado, operador_id, operador_excluido_id, prioridad, primera_respuesta_vence_en, "
            "reasignaciones FROM conversacion WHERE id = :id"
        ),
        {"id": cid},
    ).one()


def test_vencimiento_cuenta_fin_de_semana_y_salta_el_feriado(sesion):
    inicio = datetime(2026, 12, 19, 16, 25, tzinfo=UTC)
    sesion.execute(text("INSERT INTO feriado VALUES ('2026-12-20', 'Feriado ficticio')"))

    assert vencimiento_en_horario(sesion, inicio, 10) == datetime(2026, 12, 21, 11, 50, tzinfo=UTC)


def test_vencimiento_no_cuenta_dos_veces_franjas_superpuestas_ni_la_pausa(sesion):
    sesion.execute(text("DELETE FROM horario_atencion WHERE dia_semana = 1"))
    sesion.execute(
        text(
            "INSERT INTO horario_atencion (dia_semana, hora_inicio, hora_fin) "
            "VALUES (1, '08:00', '09:00'), (1, '08:45', '09:30'), (1, '12:00', '13:00')"
        )
    )
    inicio = datetime(2026, 12, 21, 12, 50, tzinfo=UTC)

    assert vencimiento_en_horario(sesion, inicio, 45) == datetime(2026, 12, 21, 16, 5, tzinfo=UTC)


def test_vencimiento_admite_el_fin_de_atencion_a_medianoche(sesion):
    sesion.execute(text("DELETE FROM horario_atencion WHERE dia_semana IN (1, 2)"))
    sesion.execute(
        text(
            "INSERT INTO horario_atencion (dia_semana, hora_inicio, hora_fin) "
            "VALUES (1, '22:00', '24:00'), (2, '08:00', '09:00')"
        )
    )
    inicio = datetime(2026, 12, 22, 3, 55, tzinfo=UTC)

    assert vencimiento_en_horario(sesion, inicio, 10) == datetime(2026, 12, 22, 12, 5, tzinfo=UTC)


def test_vencimiento_al_saltar_semanas_no_cuenta_el_dia_feriado_de_destino(sesion):
    sesion.execute(text("DELETE FROM horario_atencion"))
    sesion.execute(
        text("INSERT INTO horario_atencion (dia_semana, hora_inicio, hora_fin) VALUES (1, '08:00', '09:00')")
    )
    sesion.execute(text("INSERT INTO feriado VALUES ('2027-01-04', 'Feriado ficticio')"))
    inicio = datetime(2026, 12, 20, 12, tzinfo=UTC)

    assert vencimiento_en_horario(sesion, inicio, 125) == datetime(2027, 1, 11, 12, 5, tzinfo=UTC)
    assert vencimiento_en_horario(sesion, inicio, 2_147_483_647) is None


def test_vencimiento_reencola_excluye_al_anterior_y_da_un_plazo_al_nuevo(sesion, escenario):
    linea, anterior, _ = escenario
    sesion.execute(text("UPDATE parametro SET valor = '1' WHERE clave = 'asignacion.primera_respuesta_min'"))
    hacer_disponible(sesion, anterior, AHORA)
    cid = encolar(sesion, linea)
    assert asignar_conversacion(sesion, cid, ahora=AHORA) == anterior
    vence = AHORA + timedelta(minutes=1)
    assert asignacion_de(sesion, cid) == ("asignada", anterior, None, 0, vence, 0)
    assert procesar_temporizadores(sesion, ahora=vence - timedelta(seconds=1))["vencidas"] == 0

    assert procesar_temporizadores(sesion, ahora=vence) == {"vencidas": 1, "cerradas": 0, "asignadas": 0}
    assert asignacion_de(sesion, cid) == ("en_cola", None, anterior, 1, None, 1)
    assert asignar_conversacion(sesion, cid, ahora=vence) is None
    assert asignar_siguiente(sesion, anterior, ahora=vence) is None
    assert procesar_temporizadores(sesion, ahora=vence) == {"vencidas": 0, "cerradas": 0, "asignadas": 0}

    nuevo = sesion.execute(
        text(
            "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Funcionario de prueba', 't16-suplente@rumbo.test', 'x', 'operador') RETURNING id"
        )
    ).scalar_one()
    hacer_disponible(sesion, nuevo, vence)
    assert procesar_temporizadores(sesion, ahora=vence) == {"vencidas": 0, "cerradas": 0, "asignadas": 1}
    assert asignacion_de(sesion, cid) == ("asignada", nuevo, None, 1, vence + timedelta(minutes=1), 1)
    assert sesion.execute(
        text(
            "SELECT usuario_id, motivo, fin, motivo_fin FROM conversacion_asignacion "
            "WHERE conversacion_id = :c ORDER BY id"
        ),
        {"c": cid},
    ).all() == [(anterior, "rotacion", vence, "reasignacion_tiempo"), (nuevo, "reasignacion_tiempo", None, None)]


def test_al_abrir_horario_reparte_la_cola_por_prioridad(sesion, escenario):
    linea, operador_id, _ = escenario
    antes = AHORA.replace(hour=11, minute=44)
    apertura = antes + timedelta(minutes=1)
    hacer_disponible(sesion, operador_id, antes)
    normal = encolar(sesion, linea, abierta=antes - timedelta(hours=2))
    alta = encolar(sesion, linea, abierta=antes - timedelta(hours=1), prioridad=1)
    assert procesar_temporizadores(sesion, ahora=antes)["asignadas"] == 0

    assert procesar_temporizadores(sesion, ahora=apertura)["asignadas"] == 1
    assert asignacion_de(sesion, alta) == ("asignada", operador_id, None, 1, apertura + timedelta(minutes=10), 0)
    assert asignacion_de(sesion, normal).estado == "en_cola"


def test_expira_asignacion_anterior_al_despliegue_y_respeta_la_respuesta_humana(sesion, escenario):
    sin_respuesta, _ = esperar(sesion, escenario, timedelta(minutes=20), estado="asignada")
    respondida, _ = esperar(sesion, escenario, timedelta(minutes=20), estado="asignada")
    sesion.execute(text("DELETE FROM conversacion_asignacion WHERE conversacion_id = :id"), {"id": sin_respuesta})
    sesion.execute(
        text(
            "UPDATE conversacion SET primera_respuesta_en = :ahora, primera_respuesta_vence_en = :vence WHERE id = :id"
        ),
        {"id": respondida, "ahora": AHORA - timedelta(minutes=15), "vence": AHORA - timedelta(minutes=10)},
    )

    assert procesar_temporizadores(sesion, ahora=AHORA)["vencidas"] == 1
    assert asignacion_de(sesion, sin_respuesta) == ("en_cola", None, escenario[1], 1, None, 1)
    assert asignacion_de(sesion, respondida).estado == "asignada"


def test_backend_ejecuta_otro_ciclo_despues_de_un_fallo(monkeypatch):
    completo = Event()
    llamadas = []

    def ciclo():
        llamadas.append(None)
        if len(llamadas) == 1:
            raise RuntimeError("fallo ficticio")
        completo.set()

    assert temporizadores.INTERVALO_SEGUNDOS == 60
    monkeypatch.setattr(temporizadores, "INTERVALO_SEGUNDOS", 0.01)
    monkeypatch.setattr(temporizadores, "ejecutar_ciclo", ciclo)
    config = obtener_config().model_copy(update={"entorno": "desarrollo"})

    with TestClient(crear_aplicacion(config)):
        assert completo.wait(timeout=5)

    assert len(llamadas) >= 2
