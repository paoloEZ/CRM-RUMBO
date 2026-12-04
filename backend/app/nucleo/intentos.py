"""Límite de intentos fallidos de inicio de sesión.

Después de 5 fallos para el mismo correo en 15 minutos, ese correo queda
bloqueado hasta que pase la ventana. Vive en memoria: alcanza para un solo
servidor (la demo y el piloto). Si se escala a varios, pasa a la base.
"""

from __future__ import annotations

import threading
from collections import defaultdict, deque
from datetime import datetime, timedelta


class LimitadorIntentos:
    def __init__(self, maximo: int = 5, ventana: timedelta = timedelta(minutes=15)) -> None:
        self.maximo = maximo
        self.ventana = ventana
        self._fallos: dict[str, deque[datetime]] = defaultdict(deque)
        self._candado = threading.Lock()

    def _limpiar(self, clave: str, ahora: datetime) -> deque[datetime]:
        fallos = self._fallos[clave]
        while fallos and ahora - fallos[0] >= self.ventana:
            fallos.popleft()
        return fallos

    def bloqueado(self, clave: str, ahora: datetime) -> bool:
        with self._candado:
            return len(self._limpiar(clave.lower(), ahora)) >= self.maximo

    def registrar_fallo(self, clave: str, ahora: datetime) -> None:
        with self._candado:
            self._limpiar(clave.lower(), ahora).append(ahora)

    def limpiar(self, clave: str) -> None:
        with self._candado:
            self._fallos.pop(clave.lower(), None)
