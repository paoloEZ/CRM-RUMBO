"""Punto de entrada administrativo de P09 para importar bases de contactos."""

from hashlib import sha256
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.modulos.catalogos import ErrorAlias
from app.modulos.leads.etapas import TransicionInvalida
from app.nucleo.autenticacion import UsuarioActual, requiere_rol
from app.nucleo.bd import obtener_sesion
from app.nucleo.telefonos import Pais

from .archivos import MAX_ARCHIVO, Campo, ErrorArchivo, Formato, leer_archivo
from .confirmacion import MAX_CONFIRMACION, Confirmacion, confirmar
from .errores import exportar_errores
from .importar_inscritos import importar_inscritos
from .vista_previa import previsualizar

router = APIRouter(prefix="/importaciones/contactos", tags=["importaciones"])
router_inscritos = APIRouter(prefix="/importaciones/inscritos", tags=["importaciones"])
_MAPEO = TypeAdapter(dict[int, Campo])
Administradora = Annotated[UsuarioActual, Depends(requiere_rol("administradora"))]
Sesion = Annotated[Session, Depends(obtener_sesion)]


async def _cuerpo(solicitud: Request, limite: int) -> bytes:
    cuerpo = bytearray()
    async for bloque in solicitud.stream():
        if len(cuerpo) + len(bloque) > limite:
            raise HTTPException(413, "El archivo o su revisión supera el tamaño máximo admitido.")
        cuerpo.extend(bloque)
    return bytes(cuerpo)


async def _leer_cuerpo(solicitud: Request) -> bytes:
    return await _cuerpo(solicitud, MAX_ARCHIVO)


async def _leer_confirmacion(solicitud: Request) -> Confirmacion:
    try:
        return Confirmacion.model_validate_json(await _cuerpo(solicitud, MAX_CONFIRMACION))
    except ValidationError as error:
        mensaje = error.errors(include_input=False, include_context=False)[0]["msg"]
        raise HTTPException(422, mensaje.removeprefix("Value error, ")) from error


@router.get("/configuracion")
def configuracion(_administradora: Administradora, sesion: Sesion) -> dict:
    consultas = {
        "campanias": "SELECT id, nombre FROM crm.campania ORDER BY nombre",
        "periodos": "SELECT id, codigo AS nombre FROM crm.periodo ORDER BY captacion_desde DESC, id DESC",
        "sedes": "SELECT id, nombre FROM crm.sede WHERE activa ORDER BY nombre",
        "colegios": (
            "SELECT id, concat_ws(' · ', nombre, localidad) AS nombre "
            "FROM crm.unidad_educativa WHERE activa ORDER BY nombre"
        ),
    }
    return {
        campo: [dict(fila) for fila in sesion.execute(text(consulta)).mappings()]
        for campo, consulta in consultas.items()
    }


@router.post("/vista-previa")
def vista_previa(
    _administradora: Administradora,
    datos: Annotated[bytes, Depends(_leer_cuerpo)],
    sesion: Sesion,
    respuesta: Response,
    formato: Formato,
    pais: Pais = "BO",
    hoja: Annotated[str | None, Query(max_length=100)] = None,
    fila_encabezado: Annotated[int | None, Query(ge=1)] = None,
    mapeo: Annotated[str | None, Query(max_length=4096)] = None,
) -> dict:
    try:
        campos = _MAPEO.validate_json(mapeo) if mapeo is not None else None
        respuesta.headers["Cache-Control"] = "no-store"
        previa = previsualizar(sesion, leer_archivo(datos, formato, hoja), pais, fila_encabezado, campos)
        return {**previa, "huella": sha256(datos).hexdigest()}
    except ValidationError as error:
        raise HTTPException(422, "El mapeo de columnas no es válido.") from error
    except ErrorArchivo as error:
        raise HTTPException(422, str(error)) from error


@router.post("/confirmar")
def confirmar_contactos(
    administradora: Administradora,
    datos: Annotated[Confirmacion, Depends(_leer_confirmacion)],
    sesion: Sesion,
) -> dict:
    try:
        resultado = confirmar(sesion, datos, administradora.id)
        sesion.commit()
        return resultado
    except ErrorArchivo as error:
        sesion.rollback()
        raise HTTPException(422, str(error)) from error
    except ErrorAlias as error:
        sesion.rollback()
        raise HTTPException(409, str(error)) from error
    except IntegrityError as error:
        sesion.rollback()
        raise HTTPException(409, "Cambió algún dato de la importación. Recarga la vista previa.") from error
    except DBAPIError as error:
        sesion.rollback()
        raise HTTPException(503, "No se pudo aplicar la importación. Vuelve a intentarlo.") from error


@router.get("/{importacion}/errores")
def descargar_errores(importacion: int, administradora: Administradora, sesion: Sesion) -> Response:
    datos = exportar_errores(sesion, importacion, administradora.id)
    if datos is None:
        raise HTTPException(404, "No se encontró esa importación.")
    sesion.commit()
    return Response(
        datos,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="importacion-{importacion}-errores.csv"',
            "Cache-Control": "no-store",
        },
    )


@router_inscritos.post("/confirmar")
def confirmar_inscritos(
    administradora: Administradora,
    datos: Annotated[bytes, Depends(_leer_cuerpo)],
    sesion: Sesion,
    respuesta: Response,
    formato: Formato,
    nombre_archivo: Annotated[str, Query(min_length=1, max_length=255)],
    periodo_id: Annotated[int, Query(ge=1)],
    sede_id: Annotated[int | None, Query(ge=1)] = None,
    pais: Pais = "BO",
    hoja: Annotated[str | None, Query(max_length=100)] = None,
    fila_encabezado: Annotated[int | None, Query(ge=1, le=32767)] = None,
) -> dict:
    try:
        archivo = nombre_archivo.replace("\\", "/").rsplit("/", 1)[-1].strip()
        if not archivo or "\x00" in archivo:
            raise ErrorArchivo("El nombre del archivo no es válido.")
        resultado = importar_inscritos(
            sesion,
            datos,
            formato=formato,
            archivo=archivo,
            periodo_id=periodo_id,
            sede_id=sede_id,
            pais=pais,
            autor=administradora.id,
            hoja=hoja,
            fila_encabezado=fila_encabezado,
        )
        sesion.commit()
        respuesta.headers["Cache-Control"] = "no-store"
        return resultado
    except ErrorArchivo as error:
        sesion.rollback()
        raise HTTPException(422, str(error)) from error
    except (TransicionInvalida, IntegrityError) as error:
        sesion.rollback()
        raise HTTPException(409, "Cambió un dato del cruce. Vuelve a intentar la importación.") from error
    except DBAPIError as error:
        sesion.rollback()
        raise HTTPException(503, "No se pudo completar el cruce de inscritos. Vuelve a intentarlo.") from error
