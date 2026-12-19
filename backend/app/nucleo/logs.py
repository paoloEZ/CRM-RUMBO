"""Registros estructurados (RNF-12).

Cada línea es un objeto JSON con hora en UTC, nivel, origen, mensaje, el
identificador de la solicitud en curso y los datos extra que se pasen con
`extra={"datos": {...}}`. En desarrollo se puede pedir formato de texto con
`LOG_FORMATO=texto`.

Privacidad: nunca se registra el texto de los mensajes, teléfonos ni nombres de
contactos. Se registran identificadores internos.
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

id_solicitud_actual: ContextVar[str | None] = ContextVar("id_solicitud_actual", default=None)

_CAMPOS_ESTANDAR = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime", "datos"}


class FormatoJson(logging.Formatter):
    def format(self, registro: logging.LogRecord) -> str:
        salida: dict[str, object] = {
            "hora": datetime.fromtimestamp(registro.created, UTC).isoformat(timespec="milliseconds"),
            "nivel": registro.levelname,
            "origen": registro.name,
            "mensaje": registro.getMessage(),
        }
        id_solicitud = id_solicitud_actual.get()
        if id_solicitud:
            salida["id_solicitud"] = id_solicitud
        datos = getattr(registro, "datos", None)
        if isinstance(datos, dict):
            salida.update(datos)
        # Cualquier otro atributo agregado con extra={...}
        for clave, valor in registro.__dict__.items():
            if clave not in _CAMPOS_ESTANDAR and not clave.startswith("_"):
                salida.setdefault(clave, valor)
        if registro.exc_info:
            salida["excepcion"] = self.formatException(registro.exc_info)
        return json.dumps(salida, ensure_ascii=False, default=str)


class FormatoTexto(logging.Formatter):
    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%H:%M:%S")

    def format(self, registro: logging.LogRecord) -> str:
        texto = super().format(registro)
        datos = getattr(registro, "datos", None)
        if isinstance(datos, dict) and datos:
            texto += " " + " ".join(f"{clave}={valor}" for clave, valor in datos.items())
        id_solicitud = id_solicitud_actual.get()
        if id_solicitud:
            texto += f" [{id_solicitud}]"
        return texto


def configurar_logs(formato: str = "json", nivel: str = "INFO") -> None:
    """Deja un solo manejador en la raíz y alinea los registros de uvicorn."""
    manejador = logging.StreamHandler(sys.stdout)
    manejador.setFormatter(FormatoJson() if formato == "json" else FormatoTexto())
    raiz = logging.getLogger()
    raiz.handlers[:] = [manejador]
    raiz.setLevel(nivel)
    for nombre in ("uvicorn", "uvicorn.error"):
        registro = logging.getLogger(nombre)
        registro.handlers[:] = []
        registro.propagate = True
    # El acceso lo registra nuestro middleware, con id de solicitud y sin la query.
    logging.getLogger("uvicorn.access").disabled = True
    # SQLAlchemy solo avisa de problemas.
    logging.getLogger("sqlalchemy.engine").setLevel("WARNING")
    # La URL de Graph incluye el identificador externo de la línea.
    logging.getLogger("httpx").setLevel("WARNING")
