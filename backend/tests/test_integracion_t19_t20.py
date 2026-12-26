"""Regresión conjunta de recepción, lead y disponibilidad en PostgreSQL."""

from datetime import UTC, datetime

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("sqlalchemy")

from sqlalchemy import text  # noqa: E402

from app.canales.meta.eventos import leer  # noqa: E402
from app.modulos.bandeja.recepcion import procesar  # noqa: E402
from tests import muestras_meta  # noqa: E402
from tests.test_acciones_bandeja import asignar, historial_completo  # noqa: E402
from tests.test_asignacion import conversacion, escalar, estado, operador, sede  # noqa: E402
from tests.test_disponibilidad import EXTERNO, cambiar  # noqa: E402
from tests.test_disponibilidad import escenario as escenario  # noqa: E402
from tests.test_tiempo_real import poner_cookie  # noqa: E402


@pytest.mark.parametrize("en_espera", [False, True], ids=["conversacion-nueva", "operador-desconectado"])
def test_entrante_vincula_el_lead_antes_de_repartir_y_no_duplica_historial(sesion, escenario, en_espera):
    cliente, primero, segundo, canal = escenario
    sede_local = escalar(sesion, "SELECT sede_id FROM linea WHERE id = :id", id=canal)
    sesion.execute(text("UPDATE linea SET sede_id = NULL WHERE id = :id"), {"id": canal})
    sesion.execute(text("UPDATE parametro SET valor = 'false' WHERE clave = 'asignacion.desborde_activo'"))
    sede_externa = sede(sesion, "integración T-19 y T-20")
    externo = operador(sesion, "integracion-externo", sede_externa, senal=None)
    poner_cookie(cliente, externo)
    assert cliente.post("/bandeja/disponibilidad/senal").json() == {"estado": "disponible"}
    poner_cookie(cliente, segundo)
    assert cambiar(cliente, "disponible").status_code == 200
    sesion.execute(text("UPDATE usuario SET ultima_asignacion_en = now() WHERE id = :id"), {"id": segundo})

    contacto = escalar(sesion, "INSERT INTO contacto (tipo) VALUES ('prospecto') RETURNING id")
    persona = "T19-T20-Ficticio"
    sesion.execute(
        text("INSERT INTO contacto_identidad (contacto_id, canal, externo_id) VALUES (:id, 'whatsapp', :persona)"),
        {"id": contacto, "persona": persona},
    )
    periodo = escalar(
        sesion,
        "INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) "
        "VALUES ('2/2097', current_date - 1, current_date + 1) RETURNING id",
    )
    lead = escalar(
        sesion,
        """
        INSERT INTO lead (contacto_id, periodo_id, sede_id, etapa, motivo_perdida_id, etapa_cambiada_en)
        SELECT :contacto, :periodo, :sede, 'perdido', min(id), now() - interval '1 hour'
        FROM motivo_perdida WHERE activo RETURNING id
        """,
        contacto=contacto,
        periodo=periodo,
        sede=sede_local,
    )
    cid = None
    if en_espera:
        poner_cookie(cliente, primero)
        assert cambiar(cliente, "disponible").status_code == 200
        cid = conversacion(sesion, canal, contacto_id=contacto)
        periodo_anterior = escalar(
            sesion,
            "INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) "
            "VALUES ('1/2097', current_date - 30, current_date - 3) RETURNING id",
        )
        lead_anterior = escalar(
            sesion,
            "INSERT INTO lead (contacto_id, periodo_id, sede_id) VALUES (:contacto, :periodo, :sede) RETURNING id",
            contacto=contacto,
            periodo=periodo_anterior,
            sede=sede_externa,
        )
        sesion.execute(
            text("UPDATE conversacion SET lead_id = :lead WHERE id = :id"), {"lead": lead_anterior, "id": cid}
        )
        asignar(sesion, cid, primero, "esperando_prospecto")
        assert cambiar(cliente, "desconectado").status_code == 200
        assert estado(sesion, cid) == ("esperando_prospecto", primero)

    wamid = "wamid.integracion.T19T20"
    evento = muestras_meta.mensaje(wamid, bsuid=persona, telefono=None, momento=int(datetime.now(UTC).timestamp()))
    evento["entry"][0]["changes"][0]["value"]["metadata"]["phone_number_id"] = EXTERNO
    resumen = procesar(sesion, leer(evento))
    esperado = {"entrante_guardado": 1}
    if not en_espera:
        esperado["conversaciones_nuevas"] = 1
    assert resumen == esperado
    procesada = escalar(sesion, "SELECT conversacion_id FROM mensaje WHERE externo_id = :id", id=wamid)
    assert cid is None or cid == procesada
    assert estado(sesion, procesada) == ("asignada", segundo)
    assert escalar(sesion, "SELECT lead_id FROM conversacion WHERE id = :id", id=procesada) == lead
    assert escalar(sesion, "SELECT etapa FROM lead WHERE id = :id", id=lead) == "en_seguimiento"
    if en_espera:
        assert escalar(sesion, "SELECT etapa FROM lead WHERE id = :id", id=lead_anterior) == "nuevo"
    assert procesar(sesion, leer(evento)) == {"entrante_duplicado": 1}
    historial = [(primero, "rotacion", None, "desconexion")] if en_espera else []
    assert historial_completo(sesion, procesada) == [*historial, (segundo, "rotacion", None, None)]
    etapas = sesion.execute(
        text("SELECT etapa_anterior, etapa_nueva, origen FROM lead_etapa_historial WHERE lead_id = :id"),
        {"id": lead},
    ).all()
    assert etapas == [("perdido", "en_seguimiento", "sistema")]
