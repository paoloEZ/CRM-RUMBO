"""Chequeo de salud (RNF-12): lo usan Docker, el frontend y el monitoreo."""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app import __version__
from app.nucleo.bd import estado_bd
from app.nucleo.config import obtener_config

router = APIRouter(tags=["sistema"])
registro = logging.getLogger("rumbo.salud")


def verificador_bd() -> Callable[[], dict[str, str | None]]:
    """Se reemplaza en las pruebas para no depender de la base."""
    return estado_bd


@router.get("/salud", summary="Estado del backend y de su base de datos")
def salud(verificar: Callable[[], dict[str, str | None]] = Depends(verificador_bd)) -> JSONResponse:
    respuesta: dict[str, object] = {"version": __version__, "entorno": obtener_config().entorno}
    try:
        respuesta.update(verificar())
    except Exception:  # noqa: BLE001 - cualquier falla de la base deja el servicio degradado
        registro.exception("la base de datos no responde")
        respuesta.update({"estado": "degradado", "base": "sin conexión"})
        return JSONResponse(respuesta, status_code=503)
    respuesta["estado"] = "ok"
    return JSONResponse(respuesta)
