"""Punto de entrada de P09 para la vista previa administrativa."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.nucleo.autenticacion import UsuarioActual, requiere_rol
from app.nucleo.bd import obtener_sesion
from app.nucleo.telefonos import Pais

from .archivos import MAX_ARCHIVO, Campo, ErrorArchivo, Formato, leer_archivo
from .vista_previa import previsualizar

router = APIRouter(prefix="/importaciones/contactos", tags=["importaciones"])
_MAPEO = TypeAdapter(dict[int, Campo])


async def _leer_cuerpo(solicitud: Request) -> bytes:
    cuerpo = bytearray()
    async for bloque in solicitud.stream():
        if len(cuerpo) + len(bloque) > MAX_ARCHIVO:
            raise HTTPException(413, "El archivo supera el tamaño máximo de 5 MiB.")
        cuerpo.extend(bloque)
    return bytes(cuerpo)


@router.post("/vista-previa")
def vista_previa(
    _administradora: Annotated[UsuarioActual, Depends(requiere_rol("administradora"))],
    datos: Annotated[bytes, Depends(_leer_cuerpo)],
    sesion: Annotated[Session, Depends(obtener_sesion)],
    formato: Formato,
    pais: Pais = "BO",
    hoja: Annotated[str | None, Query(max_length=100)] = None,
    fila_encabezado: Annotated[int | None, Query(ge=1)] = None,
    mapeo: Annotated[str | None, Query(max_length=4096)] = None,
) -> dict:
    try:
        campos = _MAPEO.validate_json(mapeo) if mapeo is not None else None
        return previsualizar(sesion, leer_archivo(datos, formato, hoja), pais, fila_encabezado, campos)
    except ValidationError as error:
        raise HTTPException(422, "El mapeo de columnas no es válido.") from error
    except ErrorArchivo as error:
        raise HTTPException(422, str(error)) from error
