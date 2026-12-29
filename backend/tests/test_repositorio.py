"""Regresión de P07, atajos de P02 y transición de etapa por un envío real simulado."""

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx2")
pytest.importorskip("sqlalchemy")

from sqlalchemy import text  # noqa: E402

from app.modulos.bandeja import envio  # noqa: E402
from tests.test_asignacion import escalar  # noqa: E402
from tests.test_envio import ID_CONVERSACION  # noqa: E402
from tests.test_envio import caso as caso  # noqa: E402
from tests.test_ficha_lead import escenario as escenario  # noqa: E402
from tests.test_tiempo_real import poner_cookie  # noqa: E402

RUTA = "/repositorio/articulos"


def datos_articulo(**cambios):
    ahora = datetime.now(UTC)
    return {
        "tipo": "ficha_carrera",
        "titulo": "Ficha ficticia de Enfermería",
        "contenido": "Consulta el horario oficial de la carrera de prueba.",
        "atajo": "ficha-enfermeria",
        "vigente_desde": (ahora - timedelta(hours=1)).isoformat(),
        **cambios,
    }


def crear(cliente, **cambios):
    respuesta = cliente.post(RUTA, json=datos_articulo(**cambios))
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def publicar(cliente, articulo):
    return cliente.post(f"{RUTA}/{articulo['id']}/publicar", json={"version_id": articulo["version_id"]})


def buscar(cliente, **filtros):
    resultado = cliente.get(RUTA, params=filtros)
    assert resultado.status_code == 200, resultado.text
    return resultado.json()["articulos"]


def test_roles_borradores_publicacion_y_edicion(sesion, escenario):
    cliente, _, _, operador, otro, admin, _, _, _ = escenario
    articulo = crear(cliente)
    ruta = f"{RUTA}/{articulo['id']}"
    assert articulo["estado"] == "borrador"
    assert buscar(cliente) == []
    assert buscar(cliente, gestion="true")[0]["id"] == articulo["id"]
    assert publicar(cliente, articulo).status_code == 403
    poner_cookie(cliente, otro)
    assert cliente.get(ruta).status_code == 404
    assert cliente.patch(ruta, json=datos_articulo(version_id=articulo["version_id"])).status_code == 404
    poner_cookie(cliente, operador)
    revision = cliente.patch(ruta, json=datos_articulo(titulo="Título revisado", version_id=articulo["version_id"]))
    assert revision.status_code == 200, revision.text
    poner_cookie(cliente, admin)
    assert publicar(cliente, articulo).status_code == 409
    publicado = publicar(cliente, revision.json())
    assert publicado.status_code == 200, publicado.text
    poner_cookie(cliente, operador)
    assert buscar(cliente)[0]["titulo"] == "Título revisado"
    assert cliente.patch(ruta, json=datos_articulo(version_id=publicado.json()["version_id"])).status_code == 404
    poner_cookie(cliente, admin)
    nuevo = cliente.patch(
        ruta, json=datos_articulo(version_id=publicado.json()["version_id"], contenido="Información corregida.")
    )
    assert nuevo.status_code == 200, nuevo.text
    assert nuevo.json()["version_id"] != publicado.json()["version_id"]
    assert (
        escalar(sesion, "SELECT contenido FROM articulo_version WHERE id = :id", id=publicado.json()["version_id"])
        == articulo["contenido"]
    )


def test_vigencia_promocion_atajo_y_filtros(escenario):
    cliente, _, _, _, _, admin, sede, carrera, _ = escenario
    poner_cookie(cliente, admin)
    catalogos = cliente.get("/repositorio/catalogos")
    assert catalogos.status_code == 200, catalogos.text
    assert sede in {fila["id"] for fila in catalogos.json()["sedes"]}
    assert carrera in {fila["id"] for fila in catalogos.json()["carreras"]}
    ahora = datetime.now(UTC)
    assert cliente.post(RUTA, json=datos_articulo(tipo="promocion")).status_code == 422
    vigente = crear(
        cliente,
        tipo="promocion",
        sede_id=sede,
        carrera_id=carrera,
        vigente_hasta=(ahora + timedelta(days=1)).isoformat(),
    )
    vence = crear(
        cliente,
        atajo="pasado",
        vigente_desde=(ahora - timedelta(days=2)).isoformat(),
        vigente_hasta=(ahora - timedelta(days=1)).isoformat(),
    )
    futuro = crear(cliente, atajo="futuro", vigente_desde=(ahora + timedelta(days=1)).isoformat())
    repetido = crear(cliente)
    for articulo in (vigente, vence, futuro):
        assert publicar(cliente, articulo).status_code == 200
    assert publicar(cliente, repetido).status_code == 409
    assert [a["id"] for a in buscar(cliente, palabra="enfermeria", sede_id=sede, carrera_id=carrera)] == [vigente["id"]]
    assert buscar(cliente, palabra="pasado") == buscar(cliente, palabra="futuro") == []
    assert buscar(cliente, carrera_id=carrera + 1) == []


def _lead_vigente(sesion):
    contacto = escalar(sesion, f"SELECT contacto_id FROM conversacion WHERE id = {ID_CONVERSACION}")
    operador_anterior = escalar(
        sesion,
        "INSERT INTO usuario (nombre, email, hash_contrasena, rol) "
        "VALUES ('Operador anterior ficticio', 'anterior-t21@rumbo.test', 'x', 'operador') RETURNING id",
    )
    sesion.execute(text("UPDATE contacto SET tipo = 'prospecto' WHERE id = :id"), {"id": contacto})
    anterior, vigente = (
        sesion.execute(
            text(
                """
            INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) VALUES
                ('1/2097', current_date - 35, current_date - 3),
                ('2/2097', current_date - 1, current_date + 2)
            RETURNING id
            """
            )
        )
        .scalars()
        .all()
    )
    historico, actual = (
        sesion.execute(
            text(
                """
            INSERT INTO lead (contacto_id, periodo_id, sede_id, carrera_id, etapa, operador_ultimo_id)
            SELECT :contacto, periodo, (SELECT min(id) FROM sede), (SELECT min(id) FROM carrera),
                   'calificado', :operador
            FROM (VALUES (:anterior), (:vigente)) AS periodos(periodo)
            RETURNING id
            """
            ),
            {"contacto": contacto, "anterior": anterior, "vigente": vigente, "operador": operador_anterior},
        )
        .scalars()
        .all()
    )
    sesion.execute(text(f"UPDATE conversacion SET lead_id = :lead WHERE id = {ID_CONVERSACION}"), {"lead": historico})
    return historico, actual, operador_anterior


def _etapa_y_operador(sesion, lead):
    return sesion.execute(text("SELECT etapa, operador_ultimo_id FROM lead WHERE id = :id"), {"id": lead}).one()


@pytest.mark.parametrize(
    ("tipo", "etapa"), [("ficha_carrera", "informado"), ("promocion", "informado"), ("guion", "calificado")]
)
def test_uso_registra_version_y_atribuye_solo_el_lead_vigente(caso, sesion, monkeypatch, tipo, etapa):
    cliente, ruta, llamadas = caso
    historico, vigente, anterior = _lead_vigente(sesion)
    autor = escalar(sesion, f"SELECT operador_id FROM conversacion WHERE id = {ID_CONVERSACION}")
    assert autor != anterior
    articulo = crear(cliente, tipo=tipo, vigente_hasta=(datetime.now(UTC) + timedelta(days=1)).isoformat())
    sesion.execute(text("UPDATE articulo SET estado = 'publicado' WHERE id = :id"), {"id": articulo["id"]})
    contenido = f"Hola. {articulo['contenido']}"
    cuerpo = {"tipo": "texto", "texto": contenido, "articulo_version_id": articulo["version_id"]}
    assert cliente.post(ruta, json={**cuerpo, "texto": "Texto sin artículo"}).status_code == 422
    assert not llamadas
    enviado = cliente.post(ruta, json=cuerpo)
    assert enviado.status_code == 201, enviado.text
    assert llamadas[0][1]["text"] == {"body": contenido}
    assert (
        escalar(sesion, "SELECT articulo_version_id FROM mensaje WHERE id = :id", id=enviado.json()["id"])
        == (articulo["version_id"])
    )
    monkeypatch.setattr(envio.meta, "enviar", lambda *_: "wamid.T21.segundo")
    assert cliente.post(ruta, json=cuerpo).status_code == 201
    assert _etapa_y_operador(sesion, historico) == ("calificado", anterior)
    assert _etapa_y_operador(sesion, vigente) == (etapa, autor)
    historia = sesion.execute(
        text("SELECT etapa_anterior, etapa_nueva, origen, usuario_id FROM lead_etapa_historial WHERE lead_id = :id"),
        {"id": vigente},
    ).all()
    assert historia == ([("calificado", "informado", "sistema", autor)] if etapa == "informado" else [])


def test_no_envia_borrador_o_vencido_y_no_registra_un_fallo_de_meta(caso, sesion, monkeypatch):
    cliente, ruta, llamadas = caso
    historico, vigente, anterior = _lead_vigente(sesion)
    articulo = crear(cliente)
    cuerpo = {"tipo": "texto", "texto": articulo["contenido"], "articulo_version_id": articulo["version_id"]}
    assert cliente.post(ruta, json=cuerpo).status_code == 409
    sesion.execute(
        text("UPDATE articulo SET estado = 'publicado', vigente_hasta = now() - interval '10 min' WHERE id = :id"),
        {"id": articulo["id"]},
    )
    assert cliente.post(ruta, json=cuerpo).status_code == 409
    assert not llamadas
    sesion.execute(
        text("UPDATE articulo SET vigente_hasta = NULL WHERE id = :id"),
        {"id": articulo["id"]},
    )

    def rechazar(*_):
        raise envio.meta.ErrorEnvio("Rechazo simulado")

    monkeypatch.setattr(envio.meta, "enviar", rechazar)
    respuesta = cliente.post(ruta, json=cuerpo)
    assert respuesta.status_code == 201 and respuesta.json()["estado_entrega"] == "fallido"
    assert escalar(sesion, "SELECT articulo_version_id FROM mensaje WHERE id = :id", id=respuesta.json()["id"]) is None
    assert _etapa_y_operador(sesion, historico) == ("calificado", anterior)
    assert _etapa_y_operador(sesion, vigente) == ("calificado", anterior)
