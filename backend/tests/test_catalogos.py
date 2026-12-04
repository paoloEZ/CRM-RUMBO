"""Catálogos provisionales: el archivo de semillas y el SQL que genera el cargador."""

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from cargar_catalogos import ARCHIVO_POR_DEFECTO, ErrorDeDatos, generar_sql, lit, main  # noqa: E402

from app.nucleo.texto import normalizar_texto  # noqa: E402


@pytest.fixture(scope="module")
def datos():
    return json.loads(ARCHIVO_POR_DEFECTO.read_text(encoding="utf-8"))


def test_las_ocho_sedes_con_su_pareja(datos):
    sedes = {s["nombre"] for s in datos["sedes"]}
    assert sedes == {"Cochabamba", "Ivirgarzama", "El Alto", "La Paz", "Santa Cruz", "Puerto Quijarro", "Guayaramerín", "Cobija"}
    assert set(datos["equipos"]) == sedes
    assert all(len(correos) == 2 for correos in datos["equipos"].values())
    # Cuatro parejas, cada una con dos sedes (organización del equipo, 3/12/2026)
    parejas = {}
    for sede, correos in datos["equipos"].items():
        parejas.setdefault(tuple(sorted(correos)), []).append(sede)
    assert sorted(len(s) for s in parejas.values()) == [2, 2, 2, 2]
    assert sorted(parejas[("funcionario1@rumbo.test", "funcionario2@rumbo.test")]) == ["Cochabamba", "Ivirgarzama"]


def test_campus_florida_es_cochabamba(datos):
    alias = {(a["tipo"], normalizar_texto(a["texto"])): a["valor"] for a in datos["alias"]}
    assert alias[("sede", "campus florida")] == "Cochabamba"


def test_sql_completo_e_idempotente(datos):
    sql = generar_sql(datos)
    assert sql.count("INSERT INTO sede ") == 8
    assert sql.count("ON CONFLICT") >= 8 + 9 + 1  # sedes, carreras, periodo...
    assert "INSERT INTO oferta" in sql
    assert "'med vet y zoo'" in sql  # alias guardado normalizado
    assert sql.count("DELETE FROM usuario_sede") == 8


def test_comillas_escapadas():
    assert lit("O'Higgins") == "'O''Higgins'"
    assert lit(None) == "NULL"


@pytest.mark.parametrize(
    ("cambio", "mensaje"),
    [
        (lambda d: d["sedes"].append(dict(d["sedes"][0])), "sede repetida"),
        (lambda d: d["sedes"][0].update(departamento="XX"), "departamento desconocido"),
        (lambda d: d["alias"].append({"tipo": "sede", "texto": "x", "valor": "Tarija"}), "no existe: Tarija"),
        (lambda d: d["equipos"].update({"Tarija": []}), "equipo para una sede que no existe"),
        (lambda d: d["periodos"][0].update(captacion_hasta="2026-01-01"), "termina antes de empezar"),
    ],
)
def test_errores_claros(datos, cambio, mensaje):
    malo = copy.deepcopy(datos)
    cambio(malo)
    with pytest.raises(ErrorDeDatos, match=mensaje):
        generar_sql(malo)


def test_modo_sql_no_necesita_base(capsys):
    assert main(["--sql"]) == 0
    assert "INSERT INTO sede" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("INGENIERÍA DE SISTEMAS", "ingenieria de sistemas"),
        ("MED.VET. Y ZOO", "med vet y zoo"),
        ("  Guayaramerín  ", "guayaramerin"),
        ("🥰Sofi Vargas🩷", "sofi vargas"),
        ("Muñoz", "munoz"),
        (None, ""),
    ],
)
def test_normalizar_texto(texto, esperado):
    assert normalizar_texto(texto) == esperado
