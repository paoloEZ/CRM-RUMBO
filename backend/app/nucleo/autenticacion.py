"""Inicio de sesión, cierre y permisos por rol (HU-34, RNF-05, RNF-06).

- `POST /auth/ingresar`: correo y contraseña. Deja la sesión en una cookie
  HttpOnly firmada que vence (SESION_HORAS, 12 por defecto) y se renueva sola
  mientras el usuario la use.
- `POST /auth/salir` y `GET /auth/yo`.
- `usuario_actual` y `requiere_rol(...)`: dependencias para proteger endpoints.
  El usuario se vuelve a leer de la base en cada solicitud, así que desactivarlo
  o cambiarle el rol rige de inmediato.

Ante cualquier falla el mensaje es el mismo, para no revelar qué correos existen.
Ingresos, intentos fallidos, bloqueos y salidas quedan en la bitácora.
"""

from __future__ import annotations

import ipaddress
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.nucleo.bd import obtener_sesion
from app.nucleo.config import obtener_config
from app.nucleo.contrasenas import gastar_tiempo_igual, hashear, verificar
from app.nucleo.intentos import LimitadorIntentos
from app.nucleo.tokens import crear_token, leer_token

router = APIRouter(prefix="/auth", tags=["sesión"])

COOKIE = "rumbo_sesion"
MENSAJE_FALLO = "Correo o contraseña incorrectos."
limitador = LimitadorIntentos()
Sesion = Annotated[Session, Depends(obtener_sesion)]


class Credenciales(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    contrasena: str = Field(min_length=1, max_length=256)


@dataclass(frozen=True)
class UsuarioActual:
    id: int
    nombre: str
    email: str
    rol: str

    def como_dict(self) -> dict[str, object]:
        return asdict(self)


def _ahora() -> datetime:
    return datetime.now(UTC)


def _duracion() -> timedelta:
    return timedelta(hours=obtener_config().sesion_horas)


def _poner_cookie(respuesta: Response, usuario_id: int, rol: str, ahora: datetime) -> datetime:
    config = obtener_config()
    token = crear_token(usuario_id, rol, ahora, _duracion(), config.secreto_sesion.get_secret_value())
    respuesta.set_cookie(
        COOKIE,
        token,
        max_age=int(_duracion().total_seconds()),
        httponly=True,
        samesite="lax",
        secure=config.es_produccion,
        path="/",
    )
    return ahora + _duracion()


def _ip(solicitud: Request) -> str | None:
    if solicitud.client is None:
        return None
    try:
        return str(ipaddress.ip_address(solicitud.client.host))
    except ValueError:
        return None


def _auditar(sesion: Session, accion: str, usuario_id: int | None, detalle: dict, ip: str | None) -> None:
    sesion.execute(
        text(
            "INSERT INTO auditoria (usuario_id, accion, entidad, entidad_id, detalle, ip) "
            "VALUES (:usuario, :accion, 'usuario', :entidad_id, CAST(:detalle AS jsonb), CAST(:ip AS inet))"
        ),
        {
            "usuario": usuario_id,
            "accion": accion,
            "entidad_id": str(usuario_id) if usuario_id else None,
            "detalle": json.dumps(detalle, ensure_ascii=False),
            "ip": ip,
        },
    )


@router.post("/ingresar", summary="Iniciar sesión")
def ingresar(
    datos: Credenciales,
    solicitud: Request,
    respuesta: Response,
    sesion: Sesion,
) -> dict[str, object]:
    email = datos.email.strip().lower()
    ahora = _ahora()
    ip = _ip(solicitud)

    if limitador.bloqueado(email, ahora):
        _auditar(sesion, "sesion.bloqueada", None, {"email": email}, ip)
        sesion.commit()
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Demasiados intentos. Espera 15 minutos e inténtalo de nuevo."
        )

    fila = (
        sesion.execute(
            text("SELECT id, nombre, email, rol, activo, hash_contrasena FROM usuario WHERE lower(email) = :email"),
            {"email": email},
        )
        .mappings()
        .one_or_none()
    )
    if fila is None:
        gastar_tiempo_igual(datos.contrasena)
        correcta, rehashear, motivo = False, False, "correo_desconocido"
    else:
        correcta, rehashear = verificar(fila["hash_contrasena"], datos.contrasena)
        motivo = "contrasena" if not correcta else "inactivo" if not fila["activo"] else None

    if motivo:
        limitador.registrar_fallo(email, ahora)
        _auditar(sesion, "sesion.fallida", fila["id"] if fila else None, {"email": email, "motivo": motivo}, ip)
        sesion.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, MENSAJE_FALLO)

    if rehashear:
        sesion.execute(
            text("UPDATE usuario SET hash_contrasena = :hash WHERE id = :id"),
            {"hash": hashear(datos.contrasena), "id": fila["id"]},
        )
    limitador.limpiar(email)
    _auditar(sesion, "sesion.ingreso", fila["id"], {}, ip)
    sesion.commit()

    usuario = UsuarioActual(id=fila["id"], nombre=fila["nombre"], email=fila["email"], rol=fila["rol"])
    vence = _poner_cookie(respuesta, usuario.id, usuario.rol, ahora)
    return {"usuario": usuario.como_dict(), "vence": vence.isoformat()}


def usuario_actual(
    solicitud: Request,
    respuesta: Response,
    sesion: Sesion,
) -> UsuarioActual:
    """Dependencia: el usuario de la sesión, o 401."""
    return _usuario_autenticado(solicitud, sesion, respuesta)


def usuario_sin_renovar(solicitud: Request, sesion: Sesion) -> UsuarioActual:
    """Valida una señal de sesión sin extender la vigencia de la cookie."""
    return _usuario_autenticado(solicitud, sesion)


def _usuario_autenticado(solicitud: Request, sesion: Session, respuesta: Response | None = None) -> UsuarioActual:
    ahora = _ahora()
    datos = leer_token(solicitud.cookies.get(COOKIE), obtener_config().secreto_sesion.get_secret_value(), ahora)
    if datos is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicia sesión para continuar.")
    fila = (
        sesion.execute(
            text("SELECT id, nombre, email, rol, activo FROM usuario WHERE id = :id"),
            {"id": datos.usuario_id},
        )
        .mappings()
        .one_or_none()
    )
    if fila is None or not fila["activo"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicia sesión para continuar.")
    # Renovación: si ya pasó la mitad de la sesión, se emite una nueva.
    if respuesta is not None and datos.vence - ahora < _duracion() / 2:
        _poner_cookie(respuesta, fila["id"], fila["rol"], ahora)
    return UsuarioActual(id=fila["id"], nombre=fila["nombre"], email=fila["email"], rol=fila["rol"])


def requiere_rol(*roles: str):
    """Dependencia: el usuario de la sesión si tiene uno de los roles; si no, 403."""

    def dependencia(usuario: Annotated[UsuarioActual, Depends(usuario_actual)]) -> UsuarioActual:
        if usuario.rol not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para esta acción.")
        return usuario

    return dependencia


@router.get("/yo", summary="Usuario de la sesión actual")
def yo(usuario: Annotated[UsuarioActual, Depends(usuario_actual)]) -> dict[str, object]:
    return {"usuario": usuario.como_dict()}


@router.post("/salir", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar sesión")
def salir(solicitud: Request, sesion: Sesion) -> Response:
    datos = leer_token(solicitud.cookies.get(COOKIE), obtener_config().secreto_sesion.get_secret_value(), _ahora())
    if datos is not None:
        _auditar(sesion, "sesion.salida", datos.usuario_id, {}, _ip(solicitud))
        sesion.commit()
    respuesta = Response(status_code=status.HTTP_204_NO_CONTENT)
    respuesta.delete_cookie(COOKIE, path="/", httponly=True, samesite="lax")
    return respuesta
