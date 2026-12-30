"""Aceptación de la derivación a Plataforma desde P02 (T-22)."""

from datetime import UTC, datetime

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("sqlalchemy")

from sqlalchemy import text  # noqa: E402

from app.modulos.bandeja import derivaciones  # noqa: E402
from tests import test_ficha_lead  # noqa: E402
from tests.test_acciones_bandeja import asignar, hacer  # noqa: E402
from tests.test_asignacion import conversacion, escalar  # noqa: E402
from tests.test_ficha_lead import RUTA, ficha, guardar  # noqa: E402
from tests.test_tiempo_real import poner_cookie  # noqa: E402

_TELEFONO = "+59170002031"
escenario = test_ficha_lead.escenario
periodo_historico = test_ficha_lead.periodo_historico


def _ruta(cid):
    return f"{RUTA}/{cid}/derivaciones"


def _confirmar(cliente, cid, id):
    return cliente.post(f"{_ruta(cid)}/{id}/confirmar-envio")


@pytest.fixture
def interes(sesion, escenario):
    cliente, cid, contacto, _, _, _, sede, carrera, _ = escenario
    sesion.execute(text("UPDATE contacto SET telefono_e164 = :tel WHERE id = :id"), {"id": contacto, "tel": _TELEFONO})
    respuesta = guardar(cliente, cid, tipo="prospecto", nombre="Prospecto ficticio", sede_id=sede, carrera_id=carrera)
    assert respuesta.status_code == 204, respuesta.text
    return escalar(sesion, "SELECT lead_id FROM conversacion WHERE id = :id", id=cid)


def test_inscripcion_exige_tutor_y_usa_el_lead_vigente(sesion, escenario, interes, periodo_historico):
    cliente, cid, contacto, primero, segundo, _, sede, carrera, _ = escenario
    historico = escalar(
        sesion,
        """
        INSERT INTO lead (contacto_id, periodo_id, sede_id, carrera_id, etapa, operador_ultimo_id)
        VALUES (:contacto, :periodo, :sede, :carrera, 'informado', :operador) RETURNING id
        """,
        contacto=contacto,
        periodo=periodo_historico,
        sede=sede,
        carrera=carrera,
        operador=segundo,
    )
    sesion.execute(text("UPDATE conversacion SET lead_id = :lead WHERE id = :id"), {"lead": historico, "id": cid})
    assert guardar(cliente, cid, edad_declarada=17).status_code == 204
    respuesta = cliente.post(_ruta(cid), json={"tipo": "inscripcion"})
    assert respuesta.status_code == 422
    assert "Nombre del tutor" in respuesta.json()["detail"]
    assert cliente.get(_ruta(cid)).json() == []
    assert ficha(cliente, cid)["etapa"] == "calificado"

    assert guardar(cliente, cid, tutor={"nombre": "Tutora ficticia", "parentesco": "madre"}).status_code == 204
    creada = cliente.post(_ruta(cid), json={"tipo": "inscripcion"})
    assert creada.status_code == 201, creada.text
    assert creada.headers["cache-control"] == "no-store"
    aviso = creada.json()
    assert (aviso["estado"], aviso["enviada_en"], aviso["vence_en"]) == ("pendiente_envio", None, None)
    assert aviso["texto"] == "\n".join(
        (
            "Derivación a Plataforma · Inscripción",
            "Nombre completo: Prospecto ficticio",
            f"Teléfono: {_TELEFONO}",
            "Carrera: Carrera ficticia T-20",
            "Sede: Sede ficticia T-20",
            "Periodo: 2/2098",
            "Nombre del tutor: Tutora ficticia",
            "Parentesco del tutor: Madre",
        )
    )
    assert cliente.post(_ruta(cid), json={"tipo": "inscripcion"}).json()["id"] == aviso["id"]
    assert cliente.get(_ruta(cid)).json() == [aviso]
    assert sesion.execute(
        text("SELECT lead_id, creada_por FROM derivacion WHERE conversacion_id = :id"), {"id": cid}
    ).one() == (interes, primero)
    assert sesion.execute(
        text("SELECT etapa, operador_ultimo_id FROM lead WHERE id = :id"), {"id": historico}
    ).one() == ("informado", segundo)
    assert sesion.execute(
        text(
            "SELECT etapa_anterior, etapa_nueva, origen, usuario_id FROM lead_etapa_historial "
            "WHERE lead_id = :id AND etapa_nueva = 'derivado'"
        ),
        {"id": interes},
    ).one() == ("calificado", "derivado", "sistema", primero)
    assert ficha(cliente, cid)["etapa"] == "derivado"


@pytest.mark.parametrize(
    ("tipo", "extras", "campo_requerido", "dato"),
    [
        ("documentacion", {"ci": "CI-FICTICIO-982"}, "Detalle del documento", {"documento": "Certificado\n ficticio"}),
        (
            "factura",
            {"ci": "CI-FICTICIO-982", "numero_factura": "F-0001"},
            "Corrección pedida",
            {"correccion": "Nombre"},
        ),
        ("pago_exterior", {}, "País de residencia", {"pais_residencia": "Brasil"}),
    ],
)
def test_datos_minimos_por_tipo_sin_cambio_de_etapa(sesion, escenario, interes, tipo, extras, campo_requerido, dato):
    cliente, cid, _, _, _, _, _, _, _ = escenario
    solicitud = {"tipo": tipo, **extras}
    incompleta = cliente.post(_ruta(cid), json=solicitud)
    assert incompleta.status_code == 422 and campo_requerido in incompleta.json()["detail"]
    creada = cliente.post(_ruta(cid), json={**solicitud, **dato})
    assert creada.status_code == 201, creada.text
    assert f"{campo_requerido}: {' '.join(next(iter(dato.values())).split())}" in creada.json()["texto"].splitlines()
    assert ficha(cliente, cid)["etapa"] == "calificado"
    snapshot = escalar(sesion, "SELECT datos FROM derivacion WHERE id = :id", id=creada.json()["id"])
    assert "periodo" not in snapshot and "tutor" not in snapshot
    assert ("telefono" in snapshot) == (tipo != "factura")
    assert ("ci" in snapshot) == (tipo != "pago_exterior")
    assert ("carrera" in snapshot and "sede" in snapshot) == (tipo == "pago_exterior")


def test_ficha_incompleta_y_ci_o_telefono_de_respaldo(sesion, escenario):
    cliente, cid, contacto, _, _, _, _, _, _ = escenario
    incompleta = cliente.post(_ruta(cid), json={"tipo": "inscripcion"})
    assert incompleta.status_code == 422
    assert incompleta.json()["detail"].endswith("Nombre completo, Teléfono, Carrera, Sede, Periodo.")
    assert guardar(cliente, cid, nombre="Persona ficticia").status_code == 204
    cuerpo = {"tipo": "documentacion", "documento": "Certificado ficticio"}
    assert cliente.post(_ruta(cid), json={**cuerpo, "telefono": "sólo texto"}).status_code == 422
    assert "CI" in cliente.post(_ruta(cid), json={**cuerpo, "telefono": _TELEFONO}).json()["detail"]
    sesion.execute(text("UPDATE contacto SET ci = 'CI-FICTICIO-983' WHERE id = :id"), {"id": contacto})
    aviso = cliente.post(_ruta(cid), json={**cuerpo, "telefono": _TELEFONO})
    assert aviso.status_code == 201, aviso.text
    assert f"Teléfono: {_TELEFONO}" in aviso.json()["texto"]
    assert "CI: CI-FICTICIO-983" in aviso.json()["texto"]
    assert escalar(sesion, "SELECT telefono_e164 FROM contacto WHERE id = :id", id=contacto) is None
    nuevo = {**cuerpo, "telefono": _TELEFONO, "documento": "Otro"}
    assert cliente.post(_ruta(cid), json=nuevo).status_code == 409
    id = aviso.json()["id"]
    assert cliente.delete(f"{_ruta(cid)}/{id}").status_code == 204
    assert escalar(sesion, "SELECT estado FROM derivacion WHERE id = :id", id=id) == "cancelada"
    assert _confirmar(cliente, cid, id).status_code == 409
    assert cliente.post(_ruta(cid), json=nuevo).status_code == 201


def test_envio_idempotente_usa_horario_y_habilita_cierre(sesion, escenario, interes, monkeypatch):
    cliente, cid, _, _, _, _, _, _, _ = escenario
    viernes = datetime(2090, 5, 12, 20, 30, tzinfo=UTC)
    assert viernes.isoweekday() == 5

    class Reloj:
        @staticmethod
        def now(zona):
            return viernes.astimezone(zona)

    monkeypatch.setattr(derivaciones, "datetime", Reloj)
    sesion.execute(text("UPDATE parametro SET valor = '2' WHERE clave = 'derivacion.plazo_horas_habiles'"))
    sesion.execute(text("DELETE FROM horario_atencion"))
    sesion.execute(
        text(
            "INSERT INTO horario_atencion (dia_semana, hora_inicio, hora_fin) "
            "VALUES (1, '08:00', '17:00'), (2, '08:00', '17:00'), (5, '08:00', '17:00')"
        )
    )
    sesion.execute(text("INSERT INTO feriado (fecha, descripcion) VALUES ('2090-05-15', 'Feriado ficticio')"))
    assert hacer(cliente, cid, "cerrar", motivo="derivada").status_code == 422
    creada = cliente.post(_ruta(cid), json={"tipo": "inscripcion"})
    assert creada.status_code == 201, creada.text
    id = creada.json()["id"]
    assert hacer(cliente, cid, "cerrar", motivo="derivada").status_code == 422
    enviada = _confirmar(cliente, cid, id)
    assert enviada.status_code == 200, enviada.text
    assert enviada.json()["enviada_en"] == "2090-05-12T20:30:00Z"
    assert enviada.json()["vence_en"] == "2090-05-16T13:30:00Z"
    assert _confirmar(cliente, cid, id).json() == enviada.json()
    assert cliente.get(_ruta(cid)).json() == []
    assert hacer(cliente, cid, "cerrar", motivo="derivada").status_code == 204
    assert escalar(sesion, "SELECT motivo_cierre FROM conversacion WHERE id = :id", id=cid) == "derivada"
    assert escalar(sesion, "SELECT estado FROM derivacion WHERE id = :id", id=id) == "enviada"
    assert cliente.get(_ruta(cid)).status_code == 404


def test_permisos_y_aislamiento_de_derivaciones(sesion, escenario, interes):
    cliente, cid, _, primero, segundo, admin, _, _, _ = escenario
    cliente.cookies.clear()
    assert cliente.get(_ruta(cid)).status_code == 401
    poner_cookie(cliente, segundo)
    assert cliente.get(_ruta(cid)).status_code == 404
    assert cliente.post(_ruta(cid), json={"tipo": "inscripcion"}).status_code == 404
    poner_cookie(cliente, admin)
    creada = cliente.post(_ruta(cid), json={"tipo": "inscripcion"})
    assert creada.status_code == 201, creada.text
    id = creada.json()["id"]
    assert escalar(sesion, "SELECT creada_por FROM derivacion WHERE id = :id", id=id) == admin
    poner_cookie(cliente, segundo)
    assert _confirmar(cliente, cid, id).status_code == 404
    poner_cookie(cliente, primero)
    linea_id = escalar(sesion, "SELECT linea_id FROM conversacion WHERE id = :id", id=cid)
    otro_cid = conversacion(sesion, linea_id)
    asignar(sesion, otro_cid, primero)
    assert _confirmar(cliente, otro_cid, id).status_code == 404
    assert _confirmar(cliente, cid, id).status_code == 200
