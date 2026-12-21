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

from app.nucleo.autenticacion import COOKIE
from app.nucleo.bd import obtener_motor
from app.nucleo.config import obtener_config
from app.nucleo.tokens import leer_token

router = APIRouter()
registro = logging.getLogger("rumbo.bandeja.tiempo_real")


class AvisosBandeja:
    """Una suscripción PostgreSQL por proceso y un buzón breve por conexión."""

    def __init__(self) -> None:
        self.listo = asyncio.Event()
        self._buzones: dict[int, set[asyncio.Queue[None]]] = {}

    @contextmanager
    def suscribir(self, usuario_id: int) -> Iterator[asyncio.Queue[None]]:
        buzon: asyncio.Queue[None] = asyncio.Queue(maxsize=1)
        buzones = self._buzones.setdefault(usuario_id, set())
        buzones.add(buzon)
        try:
            yield buzon
        finally:
            buzones.remove(buzon)
            if not buzones:
                del self._buzones[usuario_id]

    def _avisar(self, usuario_id: int) -> None:
        for buzon in self._buzones.get(usuario_id, ()):
            # El cliente vuelve a consultar su bandeja. Un aviso pendiente cubre varios cambios.
            if not buzon.full():
                buzon.put_nowait(None)

    async def escuchar(self, database_url: str) -> None:
        dsn = make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)
        while True:
            try:
                async with await psycopg.AsyncConnection.connect(dsn, autocommit=True, connect_timeout=3) as conexion:
                    await conexion.execute("LISTEN rumbo_mensajes")
                    self.listo.set()
                    async for aviso in conexion.notifies():
                        if aviso.payload.isascii() and aviso.payload.isdecimal() and len(aviso.payload) <= 10:
                            self._avisar(int(aviso.payload))
            except psycopg.Error as error:
                registro.warning(
                    "se interrumpió el canal de avisos de bandeja",
                    extra={"datos": {"tipo_error": type(error).__name__}},
                )
            finally:
                self.listo.clear()
            await asyncio.sleep(1)


def notificar_entrada(sesion: Session, conversacion_id: int) -> None:
    """PostgreSQL entrega el aviso al operador solo cuando se confirma la transacción."""
    sesion.execute(
        text(
            """
            SELECT pg_notify('rumbo_mensajes', CAST(operador_id AS text))
            FROM conversacion WHERE id = :id AND operador_id IS NOT NULL
            """
        ),
        {"id": conversacion_id},
    )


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


async def _emitir(socket: WebSocket, buzon: asyncio.Queue[None], usuario_id: int, detener: CancelScope) -> None:
    try:
        while True:
            await buzon.get()
            if not await run_in_threadpool(_tiene_acceso, usuario_id):
                await socket.close(code=1008)
                return
            await socket.send_json({"tipo": "mensaje_nuevo"})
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
