"""Normalización de teléfonos (RN-30 v2). Casos con la misma forma que los de los
Excel de ejemplo (documento 06), con números ficticios."""

import pytest

from app.nucleo.telefonos import normalizar_telefono as n
from app.nucleo.telefonos import perfil_columna


@pytest.mark.parametrize(
    ("valor", "e164"),
    [
        (59171234567, "+59171234567"),  # campaña: número con 591
        (71234567, "+59171234567"),  # inscritos: 8 dígitos
        (71234567.0, "+59171234567"),  # Excel lo entrega como float
        ("7123 4567", "+59171234567"),
        ("+591 71234567", "+59171234567"),
        ("(+591) 712-34567", "+59171234567"),
        ("0059171234567", "+59171234567"),  # prefijo internacional 00
        ("5.9171234567E+10", "+59171234567"),  # notación científica de Excel
        ("60012345", "+59160012345"),
    ],
)
def test_celulares_de_bolivia(valor, e164):
    r = n(valor)
    assert (r.e164, r.estado, r.pais) == (e164, "valido", "BO")
    assert r.une_contactos


def test_fijos_de_bolivia_van_a_revision():
    assert n(44123456).estado == "probable"
    assert n("+591 22123456").e164 == "+59122123456"


@pytest.mark.parametrize(
    ("valor", "pais", "e164", "estado"),
    [
        (5569991234567, "BO", "+5569991234567", "valido"),  # Brasil con código
        ("68 991234567", "BR", "+5568991234567", "valido"),  # Brasil sin código en base de Brasil
        ("68 991234567", "BO", "+5568991234567", "probable"),  # en base boliviana: revisar
        (51912345678, "BO", "+51912345678", "valido"),  # Perú, no Brasil
        ("912345678", "PE", "+51912345678", "valido"),
        ("+56 9 1234 5678", "BO", "+56912345678", "valido"),  # Chile
        ("912345678", "CL", "+56912345678", "valido"),
        ("+54 9 11 1234 5678", "BO", "+5491112345678", "valido"),  # Argentina
        ("1112345678", "AR", "+5491112345678", "probable"),
        ("+595 981 123456", "BO", "+595981123456", "valido"),  # Paraguay
        ("981123456", "PY", "+595981123456", "valido"),
        ("+44 7911 123456", "BO", "+447911123456", "probable"),  # otro país con +
    ],
)
def test_paises_vecinos(valor, pais, e164, estado):
    r = n(valor, pais)
    assert (r.e164, r.estado) == (e164, estado)


@pytest.mark.parametrize(
    ("valor", "estado"),
    [
        (57770000, "invalido"),  # 8 dígitos que empiezan con 5
        ("68 51234 5678", "invalido"),  # celular de Brasil sin el 9
        ("123", "invalido"),
        (None, "vacio"),
        ("", "vacio"),
        ("   ", "vacio"),
        (2051234567890, "no_es_telefono"),  # identificador interno del reporte de chats
    ],
)
def test_no_utilizables(valor, estado):
    r = n(valor)
    assert r.estado == estado and r.e164 is None and not r.une_contactos


def test_celda_con_dos_numeros_usa_el_primero_util():
    r = n("71234567 / 76543210")
    assert r.e164 == "+59171234567" and r.estado == "valido"
    assert "2 números" in r.motivo
    r = n("4412345 / 71234567")  # el primero no sirve: usa el segundo
    assert r.e164 == "+59171234567"
    assert n("71234567 y 76543210").e164 == "+59171234567"


def test_el_original_se_conserva():
    assert n(" 7123-4567 ").original == "7123-4567"


def test_pais_no_admitido():
    with pytest.raises(ValueError):
        n(71234567, "US")


def test_regla_de_columna_con_identificadores_internos():
    col = perfil_columna([2051234567890, 3141234567890, 3191234567890, 5491112345678, 5519912345678])
    assert col["columna_sospechosa"]
    # Los que por azar tienen forma de celular argentino o brasileño quedan para revisar
    assert all(r.estado != "valido" for r in col["resultados"])
    assert [r.estado for r in col["resultados"]].count("probable") == 2


def test_columna_normal_no_es_sospechosa():
    col = perfil_columna([71234567, 76543210, None, "", 2051234567890])
    assert not col["columna_sospechosa"]
    assert [r.estado for r in col["resultados"]] == ["valido", "valido", "no_es_telefono"]
