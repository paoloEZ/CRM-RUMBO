"""Registra una línea de WhatsApp para que el CRM guarde sus mensajes (T-12).

Uso (con el entorno de Docker levantado):

    docker compose exec backend python scripts/registrar_linea.py --sede Cochabamba --prueba
    docker compose exec backend python scripts/registrar_linea.py --sede "Santa Cruz" \\
        --phone-number-id 123456789012345 --numero +59170000000 --nombre "WhatsApp Santa Cruz"

- Sin --phone-number-id usa META_WHATSAPP_PHONE_NUMBER_ID del .env (el número
  de prueba de Meta, guía docs/guias/conectar-whatsapp.md).
- La sede se busca por nombre, sin importar mayúsculas ni tildes.
- Si la línea ya existe, actualiza su nombre, sede, número y marca de prueba.
- Los mensajes que llegan a una línea no registrada se ignoran, con un aviso
  en el log del backend ("mensaje para una línea no registrada").

Más adelante las líneas se administran desde la pantalla de configuración (HU-36).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.nucleo.texto import normalizar_texto  # noqa: E402


def main(argumentos: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description="Registra una línea de WhatsApp.")
    lector.add_argument("--sede", required=True, help="nombre de la sede, por ejemplo Cochabamba")
    lector.add_argument("--phone-number-id", help="identificador del número en Meta (por defecto, el del .env)")
    lector.add_argument("--numero", help="número de la línea en formato internacional, por ejemplo +59170000000")
    lector.add_argument("--nombre", help="nombre visible de la línea (por defecto, 'WhatsApp <sede>')")
    lector.add_argument("--prueba", action="store_true", help="marca la línea como de prueba")
    args = lector.parse_args(argumentos)

    externo_id = args.phone_number_id or os.environ.get("META_WHATSAPP_PHONE_NUMBER_ID")
    if not externo_id or not externo_id.isdigit():
        print("Falta el identificador del número: pasa --phone-number-id")
        print("o completa META_WHATSAPP_PHONE_NUMBER_ID en el .env.")
        return 1
    if args.numero and not re.fullmatch(r"\+[1-9]\d{7,14}", args.numero):
        print("El número va en formato internacional, sin espacios: +59170000000")
        return 1
    url = os.environ.get("DATABASE_URL_MIGRACIONES") or os.environ.get("DATABASE_URL")
    if not url:
        print("Falta DATABASE_URL_MIGRACIONES o DATABASE_URL (ver .env.example).")
        return 1

    import psycopg

    with psycopg.connect(url.replace("postgresql+psycopg://", "postgresql://", 1)) as conexion:
        conexion.execute("SET search_path = crm, public")
        sedes = conexion.execute("SELECT id, nombre FROM sede WHERE activa ORDER BY id").fetchall()
        buscada = normalizar_texto(args.sede)
        coincidencias = [(i, n) for i, n in sedes if normalizar_texto(n) == buscada] or [
            (i, n) for i, n in sedes if buscada and buscada in normalizar_texto(n)
        ]
        if len(coincidencias) != 1:
            print(f"No encontré una sola sede llamada '{args.sede}'. Sedes: {', '.join(n for _, n in sedes)}")
            return 1
        sede_id, sede_nombre = coincidencias[0]
        nombre = args.nombre or f"WhatsApp {sede_nombre}" + (" (prueba)" if args.prueba else "")
        linea_id = conexion.execute(
            """
            INSERT INTO linea (canal, nombre, numero_e164, externo_id, sede_id, es_prueba)
            VALUES ('whatsapp', %s, %s, %s, %s, %s)
            ON CONFLICT (canal, externo_id) DO UPDATE SET nombre = EXCLUDED.nombre,
              numero_e164 = coalesce(EXCLUDED.numero_e164, linea.numero_e164),
              sede_id = EXCLUDED.sede_id, es_prueba = EXCLUDED.es_prueba, activa = true
            RETURNING id
            """,
            (nombre, args.numero, externo_id, sede_id, args.prueba),
        ).fetchone()[0]
    print(f"Línea {linea_id} lista: {nombre}, sede {sede_nombre}. Ya puedes escribirle por WhatsApp.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
