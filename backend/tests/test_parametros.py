"""Configuración de atención y bitácora con PostgreSQL real (T-25)."""

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("argon2")

from sqlalchemy import text  # noqa: E402

from app.modulos.admin import parametros  # noqa: E402
from app.nucleo.contrasenas import hashear  # noqa: E402

CLAVE = "contrasena-ficticia-t25"
CORREO = "prueba.parametros@rumbo.test"


def crear_usuario(sesion, rol="administradora", activo=True):
    return sesion.execute(
        text(
            "INSERT INTO usuario (nombre, email, hash_contrasena, rol, activo) "
            "VALUES ('Administración de prueba', :correo, :hash, :rol, :activo) RETURNING id"
        ),
        {"correo": CORREO, "hash": hashear(CLAVE), "rol": rol, "activo": activo},
    ).scalar_one()


def test_desborde_se_activa_y_desactiva_con_bitacora(sesion):
    uid = crear_usuario(sesion)
    assert parametros.autenticar(sesion, CORREO.upper(), CLAVE) == uid
    clave = parametros.DESBORDE
    assert dict(parametros.listar(sesion))[clave] is False
    assert parametros.cambiar(sesion, uid, clave, True)
    assert not parametros.cambiar(sesion, uid, clave, True)
    fila = sesion.execute(
        text("SELECT valor, actualizado_por FROM parametro WHERE clave = :clave"), {"clave": clave}
    ).one()
    assert fila.valor is True and fila.actualizado_por == uid
    assert parametros.cambiar(sesion, uid, clave, False)
    auditorias = sesion.execute(
        text("SELECT accion, entidad_id, detalle FROM auditoria WHERE usuario_id = :usuario ORDER BY id"),
        {"usuario": uid},
    ).all()
    assert auditorias == [
        ("parametro.cambiar", clave, {"anterior": False, "nuevo": True}),
        ("parametro.cambiar", clave, {"anterior": True, "nuevo": False}),
    ]


def test_administrador_tecnico_puede_ajustar_primera_respuesta(sesion):
    uid = crear_usuario(sesion, rol="admin_tecnico")
    assert parametros.autenticar(sesion, CORREO, CLAVE) == uid
    clave = "asignacion.primera_respuesta_min"
    assert parametros.cambiar(sesion, uid, clave, 1)
    assert dict(parametros.listar(sesion))[clave] == 1


@pytest.mark.parametrize(
    ("rol", "activo", "contrasena"),
    [("operador", True, CLAVE), ("administradora", False, CLAVE), ("administradora", True, "otra")],
)
def test_rechaza_acceso_sin_rol_activo_y_contrasena_correcta(sesion, rol, activo, contrasena):
    crear_usuario(sesion, rol, activo)
    with pytest.raises(parametros.ErrorParametros, match="cuenta de administración activa"):
        parametros.autenticar(sesion, CORREO, contrasena)


@pytest.mark.parametrize(
    ("clave", "valor"),
    [
        ("asignacion.desborde_activo", "false"),
        ("asignacion.tope_por_operador", True),
        ("asignacion.tope_por_operador", 0),
        ("ia.activa", True),
    ],
)
def test_rechaza_claves_y_valores_invalidos_sin_cambiar_la_base(sesion, clave, valor):
    uid = crear_usuario(sesion)
    antes = parametros.listar(sesion)
    with pytest.raises(parametros.ErrorParametros):
        parametros.cambiar(sesion, uid, clave, valor)
    assert parametros.listar(sesion) == antes
    assert sesion.execute(text("SELECT count(*) FROM auditoria WHERE usuario_id = :u"), {"u": uid}).scalar_one() == 0
