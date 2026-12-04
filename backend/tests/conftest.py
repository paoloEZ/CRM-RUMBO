"""Configuración común de las pruebas.

Las variables mínimas se fijan antes de importar la aplicación. Dentro de
Docker ya vienen del `.env` y se respetan (setdefault).
"""

import os

os.environ.setdefault("ENTORNO", "pruebas")
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://crm_app:x@localhost:5432/crm")
os.environ.setdefault("SECRETO_SESION", "secreto-de-pruebas")
os.environ.setdefault("LOG_FORMATO", "json")
