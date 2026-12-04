"""Recrea el esquema `crm` desde cero y aplica todas las migraciones.

Uso (con el entorno de Docker levantado):

    docker compose exec backend python scripts/recrear_base.py --si

Borra TODOS los datos del CRM, aplica las migraciones y vuelve a cargar los
catálogos provisionales (salvo con --sin-catalogos). No toca las bases de n8n
ni de Metabase. Se niega a correr si ENTORNO=produccion.
"""

import os
import subprocess
import sys
from pathlib import Path

import psycopg

RAIZ_BACKEND = Path(__file__).resolve().parent.parent


def url_libpq(url: str) -> str:
    """psycopg no entiende el prefijo de SQLAlchemy (`postgresql+psycopg://`)."""
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def main() -> int:
    if os.environ.get("ENTORNO", "").lower() == "produccion":
        print("No se recrea la base en producción.")
        return 2
    if "--si" not in sys.argv[1:]:
        print("Esto borra todos los datos del CRM. Para confirmar: python scripts/recrear_base.py --si")
        return 1
    url = os.environ.get("DATABASE_URL_MIGRACIONES")
    if not url:
        print("Falta DATABASE_URL_MIGRACIONES (ver .env.example).")
        return 1

    with psycopg.connect(url_libpq(url), autocommit=True) as conexion:
        conexion.execute("DROP SCHEMA IF EXISTS crm CASCADE")
        conexion.execute("CREATE SCHEMA crm")
    print("Esquema crm vacío. Aplicando migraciones...")

    resultado = subprocess.run(["alembic", "upgrade", "head"], cwd=RAIZ_BACKEND)
    if resultado.returncode != 0:
        return resultado.returncode
    if "--sin-catalogos" not in sys.argv[1:]:
        resultado = subprocess.run([sys.executable, "scripts/cargar_catalogos.py"], cwd=RAIZ_BACKEND)
        if resultado.returncode != 0:
            return resultado.returncode
    print("Base recreada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
