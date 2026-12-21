"""Punto de entrada del backend de Rumbo.

`aplicacion` es la app de FastAPI; `app` es la misma envuelta por el
middleware de solicitudes y el filtro del túnel, que queda por fuera de todo para que incluso los
errores 500 lleven su identificador de solicitud. Uvicorn sirve `app.main:app`.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import __version__
from app.canales.meta import webhook as webhook_meta
from app.modulos.bandeja import envio as envio_bandeja
from app.modulos.bandeja import temporizadores
from app.nucleo import autenticacion, salud
from app.nucleo.bd import cerrar_motor
from app.nucleo.config import Config, obtener_config
from app.nucleo.logs import configurar_logs, id_solicitud_actual
from app.nucleo.solicitudes import MiddlewareSolicitudes
from app.nucleo.tunel import MiddlewareTunel

registro = logging.getLogger("rumbo")


async def error_interno(_: Request, error: Exception) -> JSONResponse:
    registro.error("error no controlado", exc_info=error)
    return JSONResponse(
        {"error": "Ocurrió un error interno.", "id_solicitud": id_solicitud_actual.get()},
        status_code=500,
    )


def crear_aplicacion(config: Config | None = None) -> FastAPI:
    config = config or obtener_config()
    configurar_logs(config.log_formato, config.log_nivel)

    @asynccontextmanager
    async def ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
        registro.info("backend iniciado", extra={"datos": {"version": __version__, "entorno": config.entorno}})
        detener = asyncio.Event()
        tarea = None
        if config.entorno != "pruebas":
            tarea = asyncio.create_task(temporizadores.programar(detener))
        try:
            yield
        finally:
            if tarea is not None:
                detener.set()
                await tarea
            cerrar_motor()
            registro.info("backend detenido")

    aplicacion = FastAPI(
        title="Rumbo CRM",
        version=__version__,
        lifespan=ciclo_de_vida,
        # La documentación interactiva solo fuera de producción
        docs_url=None if config.es_produccion else "/docs",
        redoc_url=None,
        openapi_url=None if config.es_produccion else "/openapi.json",
    )
    aplicacion.add_exception_handler(Exception, error_interno)
    aplicacion.include_router(salud.router)
    aplicacion.include_router(autenticacion.router)
    aplicacion.include_router(webhook_meta.router)
    aplicacion.include_router(envio_bandeja.router)
    return aplicacion


aplicacion = crear_aplicacion()
# Por fuera: identificador de solicitud; luego, el filtro del túnel (solo webhooks desde internet).
app = MiddlewareSolicitudes(MiddlewareTunel(aplicacion))
