"""Primera asignación de conversaciones y concurrencia real (T-15)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from functools import partial
from threading import Barrier
from uuid import uuid4

import pytest

pytest.importorskip("sqlalchemy")

from sqlalchemy import text  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.canales.meta.eventos import leer  # noqa: E402
from app.modulos.bandeja import recepcion  # noqa: E402
from app.modulos.bandeja.asignacion import asignar_conversacion  # noqa: E402
from app.nucleo.bd import obtener_motor  # noqa: E402
from tests import muestras_meta as muestras  # noqa: E402

AHORA = datetime(2026, 12, 21, 15, tzinfo=UTC)


def escalar(sesion, consulta, **parametros):
    return sesion.execute(text(consulta), parametros).scalar_one()


def sede(sesion, etiqueta):
    return escalar(
        sesion,
        "INSERT INTO sede (nombre, departamento_id, ciudad) "
        "SELECT :nombre, min(id), 'Ciudad de prueba' FROM departamento RETURNING id",
        nombre=f"Sede ficticia {etiqueta}",
    )


def linea(sesion, etiqueta, sede_id):
    return escalar(
        sesion,
        "INSERT INTO linea (canal, nombre, externo_id, sede_id, es_prueba) "
        "VALUES ('whatsapp', 'Línea ficticia', :etiqueta, :sede, true) RETURNING id",
        etiqueta=etiqueta,
        sede=sede_id,
    )


def operador(sesion, etiqueta, sede_id, *, tope=1, senal=AHORA - timedelta(seconds=20)):
    usuario_id = escalar(
        sesion,
        "INSERT INTO usuario (nombre, email, hash_contrasena, rol, estado_disponibilidad, "
        "ultima_senal_en, tope_conversaciones) "
        "VALUES ('Funcionario de prueba', :correo, 'x', 'operador', 'disponible', :senal, :tope) RETURNING id",
        correo=f"{etiqueta}@rumbo.test",
        senal=senal,
        tope=tope,
    )
    sesion.execute(text("INSERT INTO usuario_sede VALUES (:u, :s)"), {"u": usuario_id, "s": sede_id})
    return usuario_id


def conversacion(sesion, linea_id, *, contacto_id=None):
    if contacto_id is None:
        contacto_id = escalar(sesion, "INSERT INTO contacto DEFAULT VALUES RETURNING id")
    return escalar(
        sesion,
        "INSERT INTO conversacion (contacto_id, linea_id, abierta_en) VALUES (:c, :l, :ahora) RETURNING id",
        c=contacto_id,
        l=linea_id,
        ahora=AHORA,
    )


def estado(sesion, conversacion_id):
    return sesion.execute(
        text("SELECT estado, operador_id FROM conversacion WHERE id = :c"),
        {"c": conversacion_id},
    ).one()


def historial(sesion, conversacion_id):
    return sesion.execute(
        text("SELECT usuario_id, motivo FROM conversacion_asignacion WHERE conversacion_id = :c ORDER BY id"),
        {"c": conversacion_id},
    ).all()


def test_primera_entrada_elige_equipo_y_no_duplica_historial(sesion, monkeypatch):
    local = sede(sesion, "primera entrada")
    ajena = sede(sesion, "otra")
    operador(sesion, "equipo-ajeno", ajena)
    primero = operador(sesion, "equipo-local-1", local)
    segundo = operador(sesion, "equipo-local-2", local)
    linea(sesion, muestras.LINEA, local)
    monkeypatch.setattr(recepcion, "asignar_conversacion", partial(asignar_conversacion, ahora=AHORA))
    evento = muestras.mensaje("wamid.T15.entrada", momento=int(AHORA.timestamp()))
    recibido = recepcion.procesar(sesion, leer(evento))
    assert recibido == {"entrante_guardado": 1, "conversaciones_nuevas": 1}
    conv = escalar(sesion, "SELECT conversacion_id FROM mensaje WHERE externo_id = 'wamid.T15.entrada'")
    assert estado(sesion, conv) == ("asignada", primero)
    assert historial(sesion, conv) == [(primero, "rotacion")]
    assert escalar(sesion, "SELECT ultima_asignacion_en FROM usuario WHERE id = :u", u=primero) == AHORA
    assert recepcion.procesar(sesion, leer(evento)) == {"entrante_duplicado": 1}
    assert historial(sesion, conv) == [(primero, "rotacion")]
    segunda = recepcion.procesar(
        sesion,
        leer(
            muestras.mensaje(
                "wamid.T15.otra", bsuid="BO.PRUEBA0000000002", telefono="59170000002", momento=int(AHORA.timestamp())
            )
        ),
    )
    assert segunda["conversaciones_nuevas"] == 1
    conv2 = escalar(sesion, "SELECT conversacion_id FROM mensaje WHERE externo_id = 'wamid.T15.otra'")
    assert estado(sesion, conv2) == ("asignada", segundo)


def test_se_consulta_el_desborde_en_cada_asignacion(sesion):
    local = sede(sesion, "sin operador elegible")
    ajena = sede(sesion, "disponible")
    operador(sesion, "sin-senal", local, senal=AHORA - timedelta(minutes=2))
    suplente = operador(sesion, "suplente", ajena)
    conv = conversacion(sesion, linea(sesion, "T15-desborde", local))

    assert asignar_conversacion(sesion, conv, ahora=AHORA) is None
    assert estado(sesion, conv) == ("en_cola", None)
    assert historial(sesion, conv) == []
    sesion.execute(text("UPDATE parametro SET valor = 'true' WHERE clave = 'asignacion.desborde_activo'"))

    assert asignar_conversacion(sesion, conv, ahora=AHORA) == suplente
    assert historial(sesion, conv) == [(suplente, "desborde")]


def test_continuidad_prevalece_sobre_equipo_y_desborde_apagado(sesion):
    local = sede(sesion, "sede nueva")
    ajena = sede(sesion, "sede anterior")
    operador(sesion, "sede-nueva", local)
    anterior = operador(sesion, "sede-anterior", ajena)
    contacto = escalar(sesion, "INSERT INTO contacto DEFAULT VALUES RETURNING id")
    previa = conversacion(sesion, linea(sesion, "T15-cierre", ajena), contacto_id=contacto)
    sesion.execute(
        text(
            "UPDATE conversacion SET estado = 'cerrada', operador_id = :u, motivo_cierre = 'resuelta', "
            "abierta_en = :fecha, cerrada_en = :fecha WHERE id = :c"
        ),
        {"u": anterior, "c": previa, "fecha": AHORA - timedelta(days=1)},
    )
    nueva = conversacion(sesion, linea(sesion, "T15-continuidad", local), contacto_id=contacto)

    assert asignar_conversacion(sesion, nueva, ahora=AHORA) == anterior
    assert historial(sesion, nueva) == [(anterior, "continuidad")]


def test_recepcion_fuera_de_horario_marca_apertura_y_mantiene_en_cola(sesion, monkeypatch):
    local = sede(sesion, "turno cerrado")
    noche = AHORA.replace(hour=5)
    operador(sesion, "turno-cerrado", local, senal=noche - timedelta(seconds=10))
    linea(sesion, muestras.LINEA, local)
    monkeypatch.setattr(recepcion, "asignar_conversacion", partial(asignar_conversacion, ahora=noche))
    evento = muestras.mensaje("wamid.T15.noche", momento=int(noche.timestamp()))

    assert recepcion.procesar(sesion, leer(evento))["entrante_guardado"] == 1
    fila = sesion.execute(
        text(
            "SELECT c.estado, c.abierta_fuera_de_horario FROM conversacion c "
            "JOIN mensaje m ON m.conversacion_id = c.id WHERE m.externo_id = 'wamid.T15.noche'"
        )
    ).one()
    assert fila == ("en_cola", True)


@pytest.fixture
def escenario_confirmado():
    """Datos ficticios visibles para conexiones independientes; limpia solo las filas que creó."""
    try:
        motor = obtener_motor()
        with motor.connect():
            pass
    except OperationalError:
        pytest.skip("no hay base de datos disponible")

    etiqueta = f"t15-{uuid4().hex}"
    with Session(motor) as sesion, sesion.begin():
        local = sede(sesion, etiqueta)
        linea_id = linea(sesion, etiqueta, local)
        usuario_id = operador(sesion, etiqueta, local)
        ids = [conversacion(sesion, linea_id), conversacion(sesion, linea_id)]
        contactos = (
            sesion.execute(text("SELECT contacto_id FROM conversacion WHERE id = ANY(:ids)"), {"ids": ids})
            .scalars()
            .all()
        )

    try:
        yield motor, usuario_id, ids
    finally:
        with Session(motor) as sesion, sesion.begin():
            sesion.execute(text("DELETE FROM conversacion_asignacion WHERE conversacion_id = ANY(:ids)"), {"ids": ids})
            sesion.execute(text("DELETE FROM conversacion WHERE id = ANY(:ids)"), {"ids": ids})
            sesion.execute(text("DELETE FROM contacto WHERE id = ANY(:ids)"), {"ids": contactos})
            sesion.execute(text("DELETE FROM linea WHERE id = :id"), {"id": linea_id})
            sesion.execute(text("DELETE FROM usuario WHERE id = :id"), {"id": usuario_id})
            sesion.execute(text("DELETE FROM sede WHERE id = :id"), {"id": local})


@pytest.mark.parametrize("misma_conversacion", [True, False], ids=["misma-conversacion", "ultimo-cupo"])
def test_dos_transacciones_respetan_asignacion_unica_y_tope(escenario_confirmado, misma_conversacion):
    motor, operador_id, ids = escenario_confirmado
    punto = Barrier(2, timeout=10)
    hora = AHORA

    def intentar(conversacion_id):
        with Session(motor) as sesion, sesion.begin():
            sesion.execute(text("SET LOCAL lock_timeout = '5s'"))
            pid = sesion.execute(text("SELECT pg_backend_pid()")).scalar_one()
            punto.wait()
            asignado = asignar_conversacion(sesion, conversacion_id, ahora=hora)
        return pid, asignado

    intentos = [ids[0], ids[0] if misma_conversacion else ids[1]]
    with ThreadPoolExecutor(max_workers=2) as hilos:
        tareas = [hilos.submit(intentar, id_conv) for id_conv in intentos]
        resultados = [tarea.result(timeout=15) for tarea in tareas]

    assert len({pid for pid, _ in resultados}) == 2
    assert [u for _, u in resultados].count(operador_id) == 1
    assert [u for _, u in resultados].count(None) == 1
    with Session(motor) as sesion:
        estados = [estado(sesion, id_conv) for id_conv in ids]
        assert estados.count(("asignada", operador_id)) == 1
        assert estados.count(("en_cola", None)) == 1
        assert [fila for id_conv in ids for fila in historial(sesion, id_conv)] == [(operador_id, "rotacion")]
        if misma_conversacion:
            assert estados[0] == ("asignada", operador_id)
