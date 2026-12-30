"""Acciones manuales de P02 (T-33)."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modulos.bandeja.asignacion import (
    CARGA,
    asignar_siguiente,
    bloquear_reparto,
    finalizar_asignaciones,
    registrar_asignacion,
)
from app.modulos.bandeja.avisos import Aviso, notificar, notificar_visibilidad
from app.modulos.bandeja.consulta import LEAD_VIGENTE, Id, Sesion, UsuarioBandeja
from app.modulos.bandeja.permisos import DATOS_ACCIONES, SEDE_CONVERSACION, acceso, acciones_disponibles

router = APIRouter(prefix="/bandeja/conversaciones", tags=["bandeja"])
_CAMBIO = "La conversación cambió mientras realizabas la acción. Revisa el estado actualizado en la bandeja."
_TOPE = "El operador ya alcanzó su tope. Puedes confirmar la transferencia igualmente."
_CUENTA_PARA_TOPE = {"asignada", "en_atencion"}


class SolicitudAccion(BaseModel):
    revision: Annotated[str, StringConstraints(min_length=1, max_length=64)]


class SolicitudTransferencia(SolicitudAccion):
    destino_id: Annotated[int, Field(gt=0, le=2**31 - 1)] | None
    motivo: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    confirmar_tope: bool = False


class SolicitudCierre(SolicitudAccion):
    motivo: Literal["resuelta", "derivada", "no_aplica", "duplicada"]


class Destino(BaseModel):
    id: int
    nombre: str
    al_tope: bool


def _conversacion(sesion: Session, conversacion_id: int, usuario: UsuarioBandeja, *, bloquear: bool) -> RowMapping:
    # Un envío en curso puede tener la fila bloqueada mientras espera a Meta.
    # Devolver un conflicto evita esperar por ese envío con el candado de reparto.
    candado = "FOR UPDATE OF cv NOWAIT" if bloquear else ""
    try:
        fila = (
            sesion.execute(
                text(
                    f"""
                SELECT cv.id, {SEDE_CONVERSACION} AS sede_id, vigente.id AS lead_vigente_id, {DATOS_ACCIONES}
                FROM conversacion cv JOIN linea l ON l.id = cv.linea_id
                JOIN contacto ct ON ct.id = cv.contacto_id
                LEFT JOIN lead ld ON ld.id = cv.lead_id
                {LEAD_VIGENTE}
                WHERE cv.id = :id
                {candado}
                """
                ),
                {**acceso(usuario), "id": conversacion_id},
            )
            .mappings()
            .one_or_none()
        )
    except OperationalError as fallo:
        if getattr(fallo.orig, "sqlstate", None) != "55P03":
            raise
        raise HTTPException(409, "La conversación está en uso. Revisa la bandeja e inténtalo de nuevo.") from None
    if fila is None:
        raise HTTPException(404, "Esta conversación no está disponible en tu bandeja.")
    return fila


def _preparar(sesion: Session, id: int, usuario: UsuarioBandeja, revision: str) -> tuple[RowMapping, datetime]:
    bloquear_reparto(sesion)
    fila = _conversacion(sesion, id, usuario, bloquear=True)
    if fila["revision_acciones"] != revision or fila["estado"] == "cerrada":
        raise HTTPException(409, _CAMBIO)
    return fila, datetime.now(UTC)


def _exigir_permiso(impedimento: str | None) -> None:
    if impedimento is not None:
        raise HTTPException(403, impedimento)


def _destinos(sesion: Session, operador_actual: int | None, destino: int | None = None) -> list[Destino]:
    filtro = "AND u.id = :destino FOR NO KEY UPDATE OF u" if destino is not None else "ORDER BY u.nombre, u.id"
    filas = sesion.execute(
        text(
            f"""
            WITH {CARGA}
            SELECT u.id, u.nombre, coalesce(c.total, 0) >= coalesce(
                u.tope_conversaciones, (SELECT CAST(valor AS integer) FROM parametro
                                       WHERE clave = 'asignacion.tope_por_operador')
            ) AS al_tope
            FROM usuario u LEFT JOIN carga c ON c.operador_id = u.id
            WHERE u.activo AND (u.rol = 'operador' OR (u.rol = 'administradora' AND u.recibe_asignaciones))
              AND u.id IS DISTINCT FROM CAST(:actual AS integer)
            {filtro}
            """
        ),
        {"actual": operador_actual, "destino": destino},
    ).mappings()
    return [Destino.model_validate(fila) for fila in filas]


def _asignar(
    sesion: Session, fila: RowMapping, destino: int, usuario: UsuarioBandeja, motivo: str, ahora: datetime
) -> None:
    minutos = sesion.execute(
        text("SELECT valor FROM parametro WHERE clave = 'asignacion.primera_respuesta_min'")
    ).scalar_one()
    estado = "asignada" if fila["estado"] == "en_cola" else fila["estado"]
    registrar_asignacion(sesion, fila["id"], destino, motivo, ahora, minutos, asignado_por=usuario.id, estado=estado)


def _actualizar_bandejas(
    sesion: Session, fila: RowMapping, ahora: datetime, aviso: Aviso, *, a_cola: bool = False
) -> None:
    anterior = fila["operador_id"]
    if anterior is not None:
        notificar(sesion, anterior, aviso)
        if fila["estado"] in _CUENTA_PARA_TOPE:
            siguiente = asignar_siguiente(sesion, anterior, ahora=ahora, omitir_conversacion=fila["id"])
            if siguiente is not None:
                sede = sesion.execute(
                    text(
                        f"""
                        SELECT {SEDE_CONVERSACION}
                        FROM conversacion cv JOIN linea l ON l.id = cv.linea_id
                        LEFT JOIN lead ld ON ld.id = cv.lead_id WHERE cv.id = :id
                        """
                    ),
                    {"id": siguiente},
                ).scalar_one()
                notificar_visibilidad(sesion, sede, cola=True)
    notificar_visibilidad(sesion, fila["sede_id"], cola=a_cola or fila["estado"] == "en_cola", vencida=fila["vencida"])


@router.post("/{conversacion_id}/tomar", status_code=204)
def tomar_conversacion(conversacion_id: Id, datos: SolicitudAccion, usuario: UsuarioBandeja, sesion: Sesion) -> None:
    fila, ahora = _preparar(sesion, conversacion_id, usuario, datos.revision)
    _exigir_permiso(acciones_disponibles(fila, usuario).tomar)
    if fila["operador_id"] is not None:
        motivo_fin = "reasignacion_tiempo" if fila["vencida"] else "administradora"
        finalizar_asignaciones(sesion, [conversacion_id], motivo_fin, ahora)
    if fila["vencida"]:
        sesion.execute(
            text(
                """
                UPDATE conversacion SET prioridad = 1, reasignaciones = least(reasignaciones + 1, 32767)
                WHERE id = :id
                """
            ),
            {"id": conversacion_id},
        )
    _asignar(sesion, fila, usuario.id, usuario, "toma", ahora)
    _actualizar_bandejas(sesion, fila, ahora, Aviso.REASIGNACION)
    sesion.commit()


@router.get("/{conversacion_id}/destinos")
def listar_destinos(conversacion_id: Id, respuesta: Response, usuario: UsuarioBandeja, sesion: Sesion) -> list[Destino]:
    fila = _conversacion(sesion, conversacion_id, usuario, bloquear=False)
    _exigir_permiso(acciones_disponibles(fila, usuario).transferir)
    respuesta.headers["Cache-Control"] = "no-store"
    return _destinos(sesion, fila["operador_id"])


@router.post("/{conversacion_id}/transferir", status_code=204)
def transferir_conversacion(
    conversacion_id: Id, datos: SolicitudTransferencia, usuario: UsuarioBandeja, sesion: Sesion
) -> None:
    fila, ahora = _preparar(sesion, conversacion_id, usuario, datos.revision)
    _exigir_permiso(acciones_disponibles(fila, usuario).transferir)
    destino = datos.destino_id
    if destino is None:
        if fila["estado"] == "en_cola":
            raise HTTPException(422, "La conversación ya está en la cola. Selecciona un operador.")
    else:
        destinos = _destinos(sesion, fila["operador_id"], destino)
        if not destinos:
            raise HTTPException(422, "Selecciona otro operador activo para la transferencia.")
        if destinos[0].al_tope and not datos.confirmar_tope:
            raise HTTPException(409, {"codigo": "destino_al_tope", "mensaje": _TOPE})
    intervencion = usuario.rol == "administradora" and fila["operador_id"] != usuario.id
    motivo = "administradora" if intervencion else "transferencia"
    finalizar_asignaciones(sesion, [conversacion_id], motivo, ahora)
    if destino is None:
        sesion.execute(
            text(
                """
                UPDATE conversacion SET estado = 'en_cola', operador_id = NULL, asignada_en = NULL,
                    primera_respuesta_vence_en = NULL, operador_excluido_id = NULL
                WHERE id = :id
                """
            ),
            {"id": conversacion_id},
        )
    else:
        _asignar(sesion, fila, destino, usuario, motivo, ahora)
    if datos.motivo:
        sesion.execute(
            text(
                """
                INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, autor_usuario_id,
                                     texto, estado_entrega, creado_en)
                VALUES (:id, 'interna', 'operador', :usuario, :motivo, 'recibido', :ahora)
                """
            ),
            {"id": conversacion_id, "usuario": usuario.id, "motivo": datos.motivo, "ahora": ahora},
        )
    _actualizar_bandejas(sesion, fila, ahora, Aviso.REASIGNACION, a_cola=destino is None)
    sesion.commit()


@router.post("/{conversacion_id}/cerrar", status_code=204)
def cerrar_conversacion(conversacion_id: Id, datos: SolicitudCierre, usuario: UsuarioBandeja, sesion: Sesion) -> None:
    fila, ahora = _preparar(sesion, conversacion_id, usuario, datos.revision)
    acciones = acciones_disponibles(fila, usuario)
    _exigir_permiso(acciones.cerrar)
    if datos.motivo == "resuelta" and acciones.resuelta is not None:
        raise HTTPException(422, acciones.resuelta)
    if datos.motivo == "derivada" and not sesion.scalar(
        text(
            "SELECT EXISTS (SELECT 1 FROM derivacion WHERE conversacion_id = :id "
            "AND unidad = 'plataforma' AND estado = 'enviada')"
        ),
        {"id": conversacion_id},
    ):
        raise HTTPException(422, "Confirma el envío a Plataforma antes de cerrar como derivada.")
    lead = fila["lead_vigente_id"] if datos.motivo == "resuelta" and fila["tipo_contacto"] == "prospecto" else None
    sesion.execute(
        text(
            """
            UPDATE conversacion SET estado = 'cerrada', cerrada_en = :ahora, cerrada_por = :usuario,
                motivo_cierre = :motivo, primera_respuesta_vence_en = NULL, operador_excluido_id = NULL,
                lead_id = coalesce(:lead, lead_id)
            WHERE id = :id
            """
        ),
        {"id": conversacion_id, "usuario": usuario.id, "motivo": datos.motivo, "ahora": ahora, "lead": lead},
    )
    finalizar_asignaciones(sesion, [conversacion_id], "cierre", ahora)
    _actualizar_bandejas(sesion, fila, ahora, Aviso.CIERRE)
    sesion.commit()
