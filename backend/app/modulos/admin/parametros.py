"""Operaciones auditadas sobre los parámetros de atención (T-25)."""

import json

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.nucleo.contrasenas import gastar_tiempo_igual, verificar

LIMITES_ENTEROS = {
    "asignacion.tope_por_operador": 1,
    "asignacion.primera_respuesta_min": 1,
    "asignacion.continuidad_dias": 0,
    "asignacion.desconexion_min": 1,
    "asignacion.alerta_sin_respuesta_min": 1,
    "cierre.inactividad_horas": 1,
}
DESBORDE = "asignacion.desborde_activo"
CLAVES = (*LIMITES_ENTEROS, DESBORDE)
MAXIMO_ENTERO_PG = 2_147_483_647


class ErrorParametros(ValueError):
    """Rechazo de configuración apto para mostrar en consola."""


def autenticar(sesion: Session, correo: str, contrasena: str) -> int:
    usuario = (
        sesion.execute(
            text("SELECT id, rol, activo, hash_contrasena FROM usuario WHERE lower(email) = :correo FOR SHARE"),
            {"correo": correo.strip().lower()},
        )
        .mappings()
        .one_or_none()
    )
    if usuario is None:
        gastar_tiempo_igual(contrasena)
    elif verificar(usuario["hash_contrasena"], contrasena)[0] and usuario["activo"]:
        if usuario["rol"] in ("administradora", "admin_tecnico"):
            return usuario["id"]
    raise ErrorParametros("Se requiere una cuenta de administración activa y credenciales válidas.")


def listar(sesion: Session) -> list[tuple[str, object]]:
    filas = sesion.execute(
        text("SELECT clave, valor FROM parametro WHERE clave = ANY(:claves) ORDER BY clave"),
        {"claves": list(CLAVES)},
    )
    return [(clave, valor) for clave, valor in filas]


def _validar(clave: str, valor: object) -> None:
    if clave == DESBORDE:
        if type(valor) is not bool:
            raise ErrorParametros("El desborde acepta true o false, sin comillas.")
        return
    minimo = LIMITES_ENTEROS.get(clave)
    if minimo is None:
        raise ErrorParametros("El parámetro no se administra con este comando.")
    if type(valor) is not int or not minimo <= valor <= MAXIMO_ENTERO_PG:
        raise ErrorParametros(f"El parámetro requiere un entero entre {minimo} y {MAXIMO_ENTERO_PG}.")


def cambiar(sesion: Session, usuario_id: int, clave: str, valor: object) -> bool:
    """Actualiza el valor y su bitácora en la misma transacción del llamador."""
    _validar(clave, valor)
    fila = sesion.execute(
        text("SELECT valor FROM parametro WHERE clave = :clave FOR UPDATE"), {"clave": clave}
    ).one_or_none()
    if fila is None:
        raise ErrorParametros("El parámetro no está en la base. Revisa las migraciones.")
    anterior = fila.valor
    if type(anterior) is type(valor) and anterior == valor:
        return False

    sesion.execute(
        text(
            "UPDATE parametro SET valor = CAST(:valor AS jsonb), actualizado_por = :usuario, actualizado_en = now() "
            "WHERE clave = :clave"
        ),
        {"clave": clave, "valor": json.dumps(valor), "usuario": usuario_id},
    )
    sesion.execute(
        text(
            "INSERT INTO auditoria (usuario_id, accion, entidad, entidad_id, detalle) "
            "VALUES (:usuario, 'parametro.cambiar', 'parametro', :clave, CAST(:detalle AS jsonb))"
        ),
        {"usuario": usuario_id, "clave": clave, "detalle": json.dumps({"anterior": anterior, "nuevo": valor})},
    )
    return True
