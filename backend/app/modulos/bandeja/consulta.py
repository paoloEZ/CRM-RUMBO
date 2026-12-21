"""Consulta de las conversaciones activas del usuario para la bandeja en vivo (T-17)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.nucleo.autenticacion import UsuarioActual, requiere_rol
from app.nucleo.bd import obtener_sesion

router = APIRouter(prefix="/bandeja", tags=["bandeja"])


class FilaBandeja(BaseModel):
    id: int
    contacto: str | None
    linea: str
    sede: str | None
    estado: Literal["asignada", "en_atencion", "esperando_prospecto"]
    ultimo_texto: str | None
    ultimo_tipo: str | None


@router.get("/conversaciones")
def listar_conversaciones(
    respuesta: Response,
    usuario: Annotated[UsuarioActual, Depends(requiere_rol("operador", "administradora"))],
    sesion: Annotated[Session, Depends(obtener_sesion)],
) -> list[FilaBandeja]:
    respuesta.headers["Cache-Control"] = "no-store"
    filas = sesion.execute(
        text(
            """
            SELECT cv.id, ct.nombre AS contacto, l.nombre AS linea, s.nombre AS sede, cv.estado,
                   left(ultimo.texto, 160) AS ultimo_texto, ultimo.tipo AS ultimo_tipo
            FROM conversacion cv
            JOIN contacto ct ON ct.id = cv.contacto_id
            JOIN linea l ON l.id = cv.linea_id
            LEFT JOIN lead ld ON ld.id = cv.lead_id
            LEFT JOIN sede s ON s.id = coalesce(l.sede_id, ld.sede_id)
            LEFT JOIN LATERAL (
                SELECT m.texto, m.tipo, m.creado_en FROM mensaje m
                WHERE m.conversacion_id = cv.id AND m.direccion IN ('entrante', 'saliente')
                ORDER BY m.creado_en DESC, m.id DESC
                LIMIT 1
            ) ultimo ON true
            WHERE cv.operador_id = :usuario AND cv.estado IN ('asignada', 'en_atencion', 'esperando_prospecto')
            ORDER BY cv.estado = 'esperando_prospecto',
                     CASE WHEN cv.estado <> 'esperando_prospecto'
                          THEN coalesce(cv.ultimo_entrante_en, cv.abierta_en) END,
                     coalesce(ultimo.creado_en, cv.abierta_en) DESC, cv.id
            """
        ),
        {"usuario": usuario.id},
    ).mappings()
    return [FilaBandeja.model_validate(fila) for fila in filas]
