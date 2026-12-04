"""Carga los catálogos provisionales (T-08): sedes, carreras, oferta, periodos, alias y equipos.

Uso (con el entorno de Docker levantado):

    docker compose exec backend python scripts/cargar_catalogos.py            # carga o actualiza
    docker compose exec backend python scripts/cargar_catalogos.py --sql      # solo muestra el SQL
    docker compose exec backend python scripts/cargar_catalogos.py --solo-si-vacio

- Lee `semillas/catalogos_provisionales.json` (o el archivo que se pase con --archivo).
- Se puede correr las veces que haga falta: actualiza lo existente sin duplicar.
- Los equipos del archivo reemplazan el equipo de cada sede que nombra. Los
  usuarios que todavía no existen se informan y se saltan (los crea T-05).
- `--solo-si-vacio` no hace nada si ya hay sedes cargadas: así el arranque del
  backend no pisa lo que una administradora haya editado.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

RAIZ_BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ_BACKEND))

from app.nucleo.texto import normalizar_texto  # noqa: E402

ARCHIVO_POR_DEFECTO = RAIZ_BACKEND / "semillas" / "catalogos_provisionales.json"
DEPARTAMENTOS = {"CH", "LP", "CB", "OR", "PT", "TJ", "SC", "BE", "PD"}
TIPOS_ALIAS = {"sede", "carrera"}


class ErrorDeDatos(ValueError):
    pass


def lit(valor: object) -> str:
    """Literal SQL. Los datos vienen de un archivo del repositorio, no de usuarios,
    pero igual se escapan las comillas."""
    if valor is None:
        return "NULL"
    if isinstance(valor, bool):
        return "true" if valor else "false"
    return "'" + str(valor).replace("'", "''") + "'"


def validar(datos: dict) -> None:
    """Revisa el archivo antes de tocar la base, con mensajes que dicen qué corregir."""
    sedes = [s["nombre"] for s in datos.get("sedes", [])]
    carreras = [c["nombre"] for c in datos.get("carreras", [])]
    if not sedes:
        raise ErrorDeDatos("el archivo no tiene sedes")
    for nombre, lista in (("sede", sedes), ("carrera", carreras)):
        repetidas = {x for x in lista if lista.count(x) > 1}
        if repetidas:
            raise ErrorDeDatos(f"{nombre} repetida: {', '.join(sorted(repetidas))}")
    for sede in datos["sedes"]:
        if sede["departamento"] not in DEPARTAMENTOS:
            raise ErrorDeDatos(f"departamento desconocido en la sede {sede['nombre']}: {sede['departamento']}")
    for periodo in datos.get("periodos", []):
        desde, hasta = date.fromisoformat(periodo["captacion_desde"]), date.fromisoformat(periodo["captacion_hasta"])
        if hasta < desde:
            raise ErrorDeDatos(f"periodo {periodo['codigo']}: la captación termina antes de empezar")
    for alias in datos.get("alias", []):
        if alias["tipo"] not in TIPOS_ALIAS:
            raise ErrorDeDatos(f"tipo de alias no admitido: {alias['tipo']}")
        catalogo = sedes if alias["tipo"] == "sede" else carreras
        if alias["valor"] not in catalogo:
            raise ErrorDeDatos(f"el alias '{alias['texto']}' apunta a una {alias['tipo']} que no existe: {alias['valor']}")
    for sede in datos.get("equipos", {}):
        if sede not in sedes:
            raise ErrorDeDatos(f"equipo para una sede que no existe: {sede}")


def generar_sql(datos: dict) -> str:
    """Todo el cambio como un solo bloque SQL (se ejecuta en una transacción)."""
    validar(datos)
    partes = ["SET search_path TO crm, public;"]

    for s in datos["sedes"]:
        partes.append(
            "INSERT INTO sede (nombre, departamento_id, ciudad) "
            f"SELECT {lit(s['nombre'])}, id, {lit(s['ciudad'])} FROM departamento WHERE codigo = {lit(s['departamento'])} "
            "ON CONFLICT (nombre) DO UPDATE SET departamento_id = EXCLUDED.departamento_id, ciudad = EXCLUDED.ciudad;"
        )

    for c in datos.get("carreras", []):
        partes.append(
            f"INSERT INTO carrera (nombre, area, nivel) VALUES ({lit(c['nombre'])}, {lit(c.get('area'))}, "
            f"{lit(c.get('nivel', 'pregrado'))}) "
            "ON CONFLICT (nombre) DO UPDATE SET area = EXCLUDED.area, nivel = EXCLUDED.nivel;"
        )

    oferta = datos.get("oferta", {})
    if oferta.get("todas_las_carreras_en_todas_las_sedes"):
        sedes = ", ".join(lit(s["nombre"]) for s in datos["sedes"])
        carreras = ", ".join(lit(c["nombre"]) for c in datos.get("carreras", []))
        partes.append(
            "INSERT INTO oferta (carrera_id, sede_id, modalidad) "
            f"SELECT c.id, s.id, {lit(oferta.get('modalidad', 'presencial'))} FROM carrera c CROSS JOIN sede s "
            f"WHERE c.nombre IN ({carreras}) AND s.nombre IN ({sedes}) "
            "ON CONFLICT (carrera_id, sede_id, modalidad) DO NOTHING;"
        )

    for p in datos.get("periodos", []):
        partes.append(
            "INSERT INTO periodo (codigo, captacion_desde, captacion_hasta, inicio_clases) VALUES "
            f"({lit(p['codigo'])}, {lit(p['captacion_desde'])}, {lit(p['captacion_hasta'])}, {lit(p.get('inicio_clases'))}) "
            "ON CONFLICT (codigo) DO UPDATE SET captacion_desde = EXCLUDED.captacion_desde, "
            "captacion_hasta = EXCLUDED.captacion_hasta, inicio_clases = EXCLUDED.inicio_clases;"
        )

    for a in datos.get("alias", []):
        tabla = "sede" if a["tipo"] == "sede" else "carrera"
        partes.append(
            "INSERT INTO alias_catalogo (tipo, texto_normalizado, ref_id) "
            f"SELECT {lit(a['tipo'])}, {lit(normalizar_texto(a['texto']))}, id FROM {tabla} WHERE nombre = {lit(a['valor'])} "
            "ON CONFLICT (tipo, texto_normalizado) DO UPDATE SET ref_id = EXCLUDED.ref_id;"
        )

    for sede, correos in datos.get("equipos", {}).items():
        partes.append(f"DELETE FROM usuario_sede WHERE sede_id = (SELECT id FROM sede WHERE nombre = {lit(sede)});")
        if correos:
            lista = ", ".join(lit(c.lower()) for c in correos)
            partes.append(
                "INSERT INTO usuario_sede (usuario_id, sede_id) "
                f"SELECT u.id, s.id FROM usuario u JOIN sede s ON s.nombre = {lit(sede)} "
                f"WHERE lower(u.email) IN ({lista}) ON CONFLICT DO NOTHING;"
            )
    return "\n".join(partes) + "\n"


def correos_de_equipos(datos: dict) -> list[str]:
    return sorted({c.lower() for correos in datos.get("equipos", {}).values() for c in correos})


def ejecutar(sql: str, datos: dict, solo_si_vacio: bool) -> int:
    import os

    import psycopg

    url = os.environ.get("DATABASE_URL_MIGRACIONES") or os.environ.get("DATABASE_URL")
    if not url:
        print("Falta DATABASE_URL_MIGRACIONES o DATABASE_URL (ver .env.example).")
        return 1
    url = url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url) as conexion:
        if solo_si_vacio and conexion.execute("SELECT count(*) FROM crm.sede").fetchone()[0] > 0:
            print("Ya hay sedes cargadas: no se cargan los catálogos provisionales.")
            return 0
        conexion.execute(sql)  # una transacción; psycopg hace commit al salir del bloque
        correos = correos_de_equipos(datos)
        existentes = {
            fila[0] for fila in conexion.execute("SELECT lower(email) FROM crm.usuario WHERE lower(email) = ANY(%s)", (correos,))
        }
    faltan = [c for c in correos if c not in existentes]
    print(
        f"Catálogos cargados: {len(datos['sedes'])} sedes, {len(datos.get('carreras', []))} carreras, "
        f"{len(datos.get('periodos', []))} periodo(s), {len(datos.get('alias', []))} alias."
    )
    if faltan:
        print(f"Equipos: {len(faltan)} usuario(s) todavía no existen y quedaron fuera: {', '.join(faltan)}")
    else:
        print("Equipos: todos los usuarios asignados a sus sedes.")
    return 0


def main(argumentos: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description="Carga los catálogos provisionales.")
    lector.add_argument("--archivo", type=Path, default=ARCHIVO_POR_DEFECTO)
    lector.add_argument("--sql", action="store_true", help="muestra el SQL sin ejecutarlo")
    lector.add_argument("--solo-si-vacio", action="store_true", help="no hace nada si ya hay sedes")
    args = lector.parse_args(argumentos)

    datos = json.loads(args.archivo.read_text(encoding="utf-8"))
    try:
        sql = generar_sql(datos)
    except (ErrorDeDatos, KeyError, ValueError) as error:
        print(f"Error en {args.archivo.name}: {error}")
        return 1
    if args.sql:
        print(sql, end="")
        return 0
    return ejecutar(sql, datos, args.solo_si_vacio)


if __name__ == "__main__":
    sys.exit(main())
