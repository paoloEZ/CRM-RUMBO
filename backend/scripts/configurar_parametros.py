"""Consulta y cambia los parámetros de atención de RUMBO (T-25)."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import warnings
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.modulos.admin import parametros  # noqa: E402
from app.nucleo.bd import cerrar_motor, obtener_motor  # noqa: E402


def main(argumentos: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description="Administra parámetros de asignación y cierre.")
    lector.add_argument("--usuario", required=True, help="correo de una administradora o administrador técnico")
    comandos = lector.add_subparsers(dest="comando", required=True)
    comandos.add_parser("listar", help="mostrar los parámetros administrados y sus valores actuales")
    cambiar = comandos.add_parser("cambiar", help="cambiar un parámetro y registrar el autor en la bitácora")
    cambiar.add_argument("clave", choices=parametros.CLAVES)
    cambiar.add_argument("valor", help="valor JSON, por ejemplo true, false o 10")
    args = lector.parse_args(argumentos)

    if args.comando == "cambiar":
        try:
            valor = json.loads(args.valor)
        except ValueError:
            lector.error("Usa un valor JSON válido, por ejemplo true, false o 10.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            contrasena = getpass.getpass("Contraseña del usuario de administración: ")
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        print("Ejecuta el comando en una terminal interactiva para ingresar la contraseña.", file=sys.stderr)
        return 2

    try:
        with Session(obtener_motor()) as sesion, sesion.begin():
            usuario_id = parametros.autenticar(sesion, args.usuario, contrasena)
            if args.comando == "listar":
                filas = parametros.listar(sesion)
            else:
                modificado = parametros.cambiar(sesion, usuario_id, args.clave, valor)
    except parametros.ErrorParametros as error:
        print(error, file=sys.stderr)
        return 1
    except SQLAlchemyError:
        print("No se pudo completar la consulta a la base del CRM.", file=sys.stderr)
        return 1
    finally:
        cerrar_motor()

    if args.comando == "listar":
        for clave, actual in filas:
            print(f"{clave} = {json.dumps(actual, ensure_ascii=False)}")
    else:
        if modificado:
            print(f"{args.clave} = {json.dumps(valor)}. Cambio registrado.")
        else:
            print(f"{args.clave} ya tiene el valor {json.dumps(valor)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
