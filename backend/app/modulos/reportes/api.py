"""Informe diario, consolidado y exportación para administradoras."""

from collections.abc import Iterator
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.orm import Session

from app.nucleo.autenticacion import UsuarioActual, requiere_rol
from app.nucleo.bd import obtener_sesion
from app.nucleo.config import Config

from . import excel, jornada

router = APIRouter(prefix="/reportes", tags=["reportes"])
Administradora = Annotated[UsuarioActual, Depends(requiere_rol("administradora"))]


def crear_motor(config: Config) -> Engine | None:
    if config.database_url_reportes is None:
        return None
    return create_engine(
        config.database_url_reportes.get_secret_value(),
        pool_pre_ping=True,
        isolation_level="REPEATABLE READ",
        connect_args={"application_name": "rumbo-reportes", "options": "-c default_transaction_read_only=on"},
    )


def obtener_fuente(solicitud: Request) -> Iterator[Connection]:
    motor = solicitud.app.state.motor_reportes
    if motor is None:
        raise HTTPException(503, "La conexión de solo lectura para reportes no está configurada.")
    with motor.connect() as conexion:
        yield conexion


Fuente = Annotated[Connection, Depends(obtener_fuente)]


def _consultar(conexion: Connection, desde: date, hasta: date | None) -> dict:
    fin = hasta or desde
    if fin < desde:
        raise HTTPException(422, "La fecha final debe ser igual o posterior a la inicial.")
    return jornada.consultar(conexion, desde, fin)


@router.get("/jornada")
def informe_diario(
    _administradora: Administradora, conexion: Fuente, respuesta: Response, desde: date, hasta: date | None = None
) -> dict:
    respuesta.headers["Cache-Control"] = "no-store"
    return _consultar(conexion, desde, hasta)


@router.get("/jornada/excel")
def descargar_excel(
    administradora: Administradora,
    conexion: Fuente,
    sesion: Annotated[Session, Depends(obtener_sesion)],
    desde: date,
    hasta: date | None = None,
) -> Response:
    informe = _consultar(conexion, desde, hasta)
    contenido = excel.exportar(informe)
    fin = informe["hasta"].isoformat()
    sesion.execute(
        text(
            "INSERT INTO crm.auditoria (usuario_id, accion, entidad, detalle) "
            "VALUES (:usuario, 'exportacion.crear', 'reporte_jornada', "
            "jsonb_build_object('desde', CAST(:desde AS date), 'hasta', CAST(:hasta AS date)))"
        ),
        {"usuario": administradora.id, "desde": desde, "hasta": informe["hasta"]},
    )
    sesion.commit()
    return Response(
        contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="reporte-jornada-{desde.isoformat()}-{fin}.xlsx"',
            "Cache-Control": "no-store",
        },
    )
