"""Disponibilidad y señal de sesión de los operadores (T-19)."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modulos.bandeja.asignacion import asignar_siguiente, bloquear_reparto, devolver_por_desconexion
from app.modulos.bandeja.avisos import Aviso, notificar, notificar_cambios_cola
from app.modulos.bandeja.consulta import Sesion, UsuarioBandeja
from app.nucleo.autenticacion import UsuarioActual, usuario_sin_renovar

router = APIRouter(prefix="/bandeja/disponibilidad", tags=["bandeja"])
Estado = Literal["disponible", "pausa", "desconectado"]
UsuarioSenal = Annotated[UsuarioActual, Depends(usuario_sin_renovar)]
_HABILITADO = "activo AND (rol = 'operador' OR (rol = 'administradora' AND recibe_asignaciones))"


class Disponibilidad(BaseModel):
    estado: Estado


@router.post("/senal")
def registrar_senal(usuario: UsuarioSenal, sesion: Sesion, respuesta: Response) -> Disponibilidad | None:
    if usuario.rol not in ("operador", "administradora"):
        raise HTTPException(403, "Tu usuario no recibe conversaciones.")
    estado = sesion.scalar(
        text(
            f"""
            UPDATE usuario SET ultima_senal_en = greatest(ultima_senal_en, statement_timestamp())
            WHERE id = :id AND {_HABILITADO}
            RETURNING estado_disponibilidad
            """
        ),
        {"id": usuario.id},
    )
    sesion.commit()
    respuesta.headers["Cache-Control"] = "no-store"
    return Disponibilidad(estado=estado) if estado is not None else None


def _desconectar(sesion: Session, operador_id: int, ahora: datetime) -> None:
    # Un envío a WhatsApp puede mantener bloqueada una conversación.
    # La desconexión puede reintentarse sin esperar ese envío con el candado de reparto.
    try:
        ids = list(
            sesion.scalars(
                text(
                    """
                    SELECT id FROM conversacion WHERE operador_id = :id AND estado IN ('asignada', 'en_atencion')
                    ORDER BY id FOR UPDATE NOWAIT
                    """
                ),
                {"id": operador_id},
            )
        )
    except OperationalError as fallo:
        if getattr(fallo.orig, "sqlstate", None) != "55P03":
            raise
        raise HTTPException(409, "Hay una conversación en uso. Vuelve a intentar desconectarte.") from None
    if ids:
        devolver_por_desconexion(sesion, ids, ahora)
        notificar(sesion, operador_id, Aviso.REASIGNACION)
        notificar_cambios_cola(sesion, ids)


@router.post("")
def cambiar_disponibilidad(datos: Disponibilidad, usuario: UsuarioBandeja, sesion: Sesion) -> Disponibilidad:
    bloquear_reparto(sesion)
    anterior = sesion.scalar(
        text(f"SELECT estado_disponibilidad FROM usuario WHERE id = :id AND {_HABILITADO} FOR NO KEY UPDATE"),
        {"id": usuario.id},
    )
    if anterior is None:
        raise HTTPException(403, "Tu usuario no recibe conversaciones.")
    if anterior == datos.estado:
        return datos

    ahora = datetime.now(UTC)
    sesion.execute(
        text(
            """
            UPDATE usuario SET estado_disponibilidad = :estado, estado_cambiado_en = :ahora,
                ultima_senal_en = :ahora WHERE id = :id
            """
        ),
        {"id": usuario.id, "estado": datos.estado, "ahora": ahora},
    )
    sesion.execute(
        text("INSERT INTO usuario_estado_historial (usuario_id, estado, desde) VALUES (:id, :estado, :ahora)"),
        {"id": usuario.id, "estado": datos.estado, "ahora": ahora},
    )
    if datos.estado == "disponible":
        siguiente = asignar_siguiente(sesion, usuario.id, ahora=ahora)
        if siguiente is not None:
            notificar_cambios_cola(sesion, [siguiente])
    elif datos.estado == "desconectado":
        _desconectar(sesion, usuario.id, ahora)
    sesion.commit()
    return datos
