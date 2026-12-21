"""Avisos de bandeja por WebSocket (T-17)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from urllib.parse import urlsplit

import psycopg
from anyio import CancelScope, create_task_group, fail_after, move_on_after
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.modulos.bandeja.avisos import Aviso
from app.nucleo.autenticacion import COOKIE
from app.nucleo.bd import obtener_motor
from app.nucleo.config import obtener_config
from app.nucleo.tokens import leer_token

router = APIRouter()
registro = logging.getLogger("rumbo.bandeja.tiempo_real")


class Buzon:
    def __init__(self) -> None:
        self._listo = asyncio.Event()
        self._pendientes: dict[Aviso, None] = {}

    def agregar(self, tipo: Aviso) -> None:
        # Cada tipo pendiente ocupa un solo lugar. La bandeja volverá a consultar el estado actual.
        self._pendientes[tipo] = None
        self._listo.set()

    async def recibir(self) -> tuple[Aviso, ...]:
        await self._listo.wait()
        tipos = tuple(self._pendientes)
        self._pendientes.clear()
        self._listo.clear()
        return tipos


class AvisosBandeja:
    """Una suscripción PostgreSQL por proceso y un buzón breve por conexión."""

    def __init__(self) -> None:
        self.listo = asyncio.Event()
        self._buzones: dict[int, set[Buzon]] = {}

    @contextmanager
    def suscribir(self, usuario_id: int) -> Iterator[Buzon]:
        buzon = Buzon()
        buzones = self._buzones.setdefault(usuario_id, set())
        buzones.add(buzon)
        try:
            yield buzon
        finally:
            buzones.remove(buzon)
            if not buzones:
                del self._buzones[usuario_id]

    def _avisar(self, usuario_id: int, tipo: Aviso) -> None:
        for buzon in self._buzones.get(usuario_id, ()):
            buzon.agregar(tipo)

    async def escuchar(self, database_url: str) -> None:
        dsn = make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)
        reconexion = False
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(dsn, autocommit=True, connect_timeout=3) as conexion:
                    await conexion.execute("LISTEN rumbo_bandeja")
                    self.listo.set()
                    if reconexion:
                        for usuario_id in self._buzones:
                            self._avisar(usuario_id, Aviso.SINCRONIZAR)
                    reconexion = True
                    async for aviso in conexion.notifies():
                        tipo, _, usuario = aviso.payload.partition(":")
                        if usuario.isascii() and usuario.isdecimal() and len(usuario) <= 10 and tipo in Aviso:
                            self._avisar(int(usuario), Aviso(tipo))
            except psycopg.Error as error:
                registro.warning(
                    "se interrumpió el canal de avisos de bandeja",
                    extra={"datos": {"tipo_error": type(error).__name__}},
                )
            finally:
                self.listo.clear()
            await asyncio.sleep(1)


def _mismo_origen(socket: WebSocket) -> bool:
    origenes = socket.headers.getlist("origin")
    hosts = socket.headers.getlist("host")
    if len(origenes) != 1 or len(hosts) != 1:
        return False
    try:
        origen = urlsplit(origenes[0])
    except ValueError:
        return False
    return (
        origen.scheme in ("http", "https")
        and bool(origen.netloc)
        and origen.netloc.lower() == hosts[0].lower()
        and origen.username is None
        and not (origen.path or origen.query or origen.fragment)
    )


def _tiene_acceso(usuario_id: int) -> bool:
    with Session(obtener_motor()) as sesion:
        return (
            sesion.execute(
                text("SELECT 1 FROM usuario WHERE id = :id AND activo AND rol IN ('operador', 'administradora')"),
                {"id": usuario_id},
            ).scalar_one_or_none()
            is not None
        )


async def _emitir(socket: WebSocket, buzon: Buzon, usuario_id: int, detener: CancelScope) -> None:
    try:
        while True:
            tipos = await buzon.recibir()
            if not await run_in_threadpool(_tiene_acceso, usuario_id):
                await socket.close(code=1008)
                return
            for tipo in tipos:
                await socket.send_json({"tipo": tipo})
    except SQLAlchemyError:
        with suppress(WebSocketDisconnect):
            await socket.close(code=1013)
    except WebSocketDisconnect:
        pass
    finally:
        detener.cancel()


@router.websocket("/ws")
async def escuchar_bandeja(socket: WebSocket) -> None:
    if not _mismo_origen(socket):
        await socket.close(code=1008)
        return
    token = socket.cookies.get(COOKIE)
    if not token or not token.isascii():
        await socket.close(code=1008)
        return
    datos = leer_token(token, obtener_config().secreto_sesion.get_secret_value(), datetime.now(UTC))
    if datos is None:
        await socket.close(code=1008)
        return
    avisos: AvisosBandeja = socket.app.state.avisos_bandeja
    try:
        if not await run_in_threadpool(_tiene_acceso, datos.usuario_id):
            await socket.close(code=1008)
            return
        with fail_after(2):
            await avisos.listo.wait()
    except (SQLAlchemyError, TimeoutError):
        await socket.close(code=1013)
        return

    with avisos.suscribir(datos.usuario_id) as buzon:
        await socket.accept()
        restante = (datos.vence - datetime.now(UTC)).total_seconds()
        with move_on_after(restante) as plazo:
            async with create_task_group() as tareas:
                tareas.start_soon(_emitir, socket, buzon, datos.usuario_id, tareas.cancel_scope)
                try:
                    if (await socket.receive())["type"] != "websocket.disconnect":
                        await socket.close(code=1008)
                finally:
                    tareas.cancel_scope.cancel()
        if plazo.cancelled_caught:
            with suppress(WebSocketDisconnect):
                await socket.close(code=1008)
