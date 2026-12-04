"""Punto de entrada del backend de Rumbo.

Por ahora solo responde el chequeo de salud para que Docker sepa que el
contenedor está vivo. La configuración, la base de datos y los registros
estructurados llegan en T-04.
"""

from fastapi import FastAPI

app = FastAPI(title="Rumbo CRM", version="0.1.0")


@app.get("/salud", tags=["sistema"])
def salud() -> dict[str, str]:
    return {"estado": "ok"}
