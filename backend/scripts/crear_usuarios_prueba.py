"""Crea los usuarios de prueba y completa las parejas por sede (T-05, T-25).

Uso (con el entorno de Docker levantado):

    docker compose exec backend python scripts/crear_usuarios_prueba.py
    docker compose exec backend python scripts/crear_usuarios_prueba.py --contrasena "una-clave-larga"

- 8 operadores ("Funcionario 1" a "Funcionario 8"), 2 administradoras y 1
  administrador técnico, todos con correos ficticios @rumbo.test.
- Sin --contrasena, genera una al azar y la muestra una sola vez: anótala.
- Si un usuario ya existe, actualiza su nombre y rol, y solo cambia la
  contraseña si se pasa --contrasena.
- Al final vuelve a cargar los catálogos para asignar las parejas por sede.
- Se niega a correr si ENTORNO=produccion.
"""

from __future__ import annotations

import argparse
import os
import secrets
import subprocess
import sys
from pathlib import Path

RAIZ_BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ_BACKEND))

from app.nucleo.contrasenas import LARGO_MINIMO, hashear  # noqa: E402

USUARIOS = (
    [(f"Funcionario {n}", f"funcionario{n}@rumbo.test", "operador") for n in range(1, 9)]
    + [(f"Administradora {n}", f"administradora{n}@rumbo.test", "administradora") for n in range(1, 3)]
    + [("Admin Técnico", "admin@rumbo.test", "admin_tecnico")]
)


def main(argumentos: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description="Crea los usuarios de prueba.")
    lector.add_argument("--contrasena", help=f"contraseña para todos (mínimo {LARGO_MINIMO} caracteres)")
    args = lector.parse_args(argumentos)

    if os.environ.get("ENTORNO", "").lower() == "produccion":
        print("No se crean usuarios de prueba en producción.")
        return 2
    url = os.environ.get("DATABASE_URL_MIGRACIONES") or os.environ.get("DATABASE_URL")
    if not url:
        print("Falta DATABASE_URL_MIGRACIONES o DATABASE_URL (ver .env.example).")
        return 1
    if args.contrasena is not None and len(args.contrasena) < LARGO_MINIMO:
        print(f"La contraseña debe tener al menos {LARGO_MINIMO} caracteres.")
        return 1

    contrasena = args.contrasena or secrets.token_urlsafe(12)
    hash_nuevo = hashear(contrasena)

    import psycopg

    creados, actualizados = 0, 0
    with psycopg.connect(url.replace("postgresql+psycopg://", "postgresql://", 1)) as conexion:
        for nombre, email, rol in USUARIOS:
            existente = conexion.execute("SELECT id FROM crm.usuario WHERE lower(email) = %s", (email,)).fetchone()
            if existente is None:
                conexion.execute(
                    "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) VALUES (%s, %s, %s, %s)",
                    (nombre, email, hash_nuevo, rol),
                )
                creados += 1
            else:
                conexion.execute(
                    "UPDATE crm.usuario SET nombre = %s, rol = %s, activo = true"
                    + (", hash_contrasena = %s" if args.contrasena else "")
                    + " WHERE id = %s",
                    (nombre, rol, hash_nuevo, existente[0]) if args.contrasena else (nombre, rol, existente[0]),
                )
                actualizados += 1

    print(f"Usuarios de prueba: {creados} creados, {actualizados} actualizados.")
    if creados or args.contrasena:
        print(f"Contraseña{' de los nuevos' if creados and not args.contrasena else ''}: {contrasena}")
        print("(No se vuelve a mostrar. Correos: funcionario1@rumbo.test ... funcionario8@rumbo.test,")
        print(" administradora1@rumbo.test, administradora2@rumbo.test, admin@rumbo.test)")

    # Las parejas por sede solo se asignan a usuarios existentes: se vuelven a cargar.
    return subprocess.run([sys.executable, "scripts/cargar_catalogos.py"], cwd=RAIZ_BACKEND).returncode


if __name__ == "__main__":
    sys.exit(main())
