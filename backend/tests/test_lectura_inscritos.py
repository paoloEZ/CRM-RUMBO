"""Lectura de Plataforma con Excel y CSV ficticios."""

from datetime import date
from io import BytesIO

import pytest
from openpyxl import Workbook

from app.modulos.importaciones.archivos import ErrorArchivo
from app.modulos.importaciones.inscritos import Captacion, FechaLeida, leer_inscritos

CAPTACION = Captacion(date(2026, 11, 1), date(2026, 12, 31), date(2026, 12, 22))


def test_excel_de_plataforma_con_encabezado_desplazado_y_sin_ci():
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Plataforma ficticia"
    hoja["B2"] = "Informe ficticio"
    encabezados = [
        "Fecha Inscripción",
        "Nombre completo",
        "Celular",
        "Colegio / LUGAR",
        "Como ha conocido la universidad",
        "Carerra",
        "Tipo de Beca",
        "FECHA DE NACIMIENTO",
    ]
    datos = [
        date(2026, 12, 16),
        "Prueba Fictícia",
        70001101,
        "Colegio Ficticio - Localidad A",
        "Recomendación",
        "Medicina",
        "Beca ficticia",
        date(2009, 1, 12),
    ]
    for columna, (encabezado, valor) in enumerate(zip(encabezados, datos, strict=True), start=2):
        hoja.cell(7, columna, encabezado)
        hoja.cell(8, columna, valor)
    buffer = BytesIO()
    libro.save(buffer)
    libro.close()

    lectura = leer_inscritos(buffer.getvalue(), "xlsx", captacion=CAPTACION)
    assert lectura.hoja == "Plataforma ficticia"
    assert lectura.encabezado.numero == 7
    assert list(lectura.mapeo) == list(range(2, 10))
    inscrito = lectura.inscritos[0]
    assert inscrito.fila.numero == 8 and inscrito.ci is None
    assert inscrito.nombre_normalizado == "prueba ficticia"
    assert inscrito.telefono.e164 == "+59170001101"
    assert (inscrito.colegio, inscrito.localidad) == ("Colegio Ficticio", "Localidad A")
    assert (inscrito.medio_conocimiento, inscrito.carrera, inscrito.tipo_beca) == (
        "Recomendación",
        "Medicina",
        "Beca ficticia",
    )
    assert inscrito.fecha_inscripcion.valor == date(2026, 12, 16)
    assert inscrito.fecha_nacimiento.valor == date(2009, 1, 12)


def test_fecha_dudosa_conserva_el_texto_y_nombre_vacio_conserva_la_fila():
    archivo = (
        "Informe ficticio\n;Nombre;Fecha Inscripción;Fecha de Nacimiento;CI;Colegio/Lugar;Localidad\n"
        ";Prueba Ficticia;30/11/20026;01/12/2020; 00-fict-1 a ;Colegio Ficticio - A;Localidad B\n"
        ";Prueba Dos;23/11/2006;01/12/2008;;;\n"
        ";;12/12/2026;01/12/2008;;;\n"
    ).encode()
    resultado = leer_inscritos(archivo, "csv", captacion=CAPTACION)
    assert resultado.encabezado.numero == 2
    assert [fila.numero for fila in resultado.filas_sin_nombre] == [5]
    assert resultado.filas_sin_nombre[0].celdas[2] == "12/12/2026"
    uno, dos = resultado.inscritos
    assert uno.ci == "00-FICT-1A"
    assert uno.fecha_inscripcion == FechaLeida(None, "30/11/20026", True)
    assert uno.fecha_nacimiento == FechaLeida(None, "01/12/2020", True)
    assert uno.localidad == "Localidad B"
    assert dos.fecha_inscripcion == FechaLeida(None, "23/11/2006", True)
    assert dos.fecha_nacimiento == FechaLeida(date(2008, 12, 1), "01/12/2008")


@pytest.mark.parametrize(
    ("nacimiento", "dudosa"),
    [("22/12/1946", False), ("21/12/1945", True), ("22/12/2014", False), ("23/12/2014", True), ("", False)],
)
def test_limites_de_edad_se_calculan_con_fecha_de_la_inscripcion(nacimiento, dudosa):
    archivo = f"Nombre,Fecha de Nacimiento,Fecha de Inscripción\nPrueba Ficticia,{nacimiento},22/12/2026\n".encode()
    inscrito = leer_inscritos(archivo, "csv", captacion=CAPTACION).inscritos[0]
    assert inscrito.fecha_nacimiento.dudosa is dudosa
    assert inscrito.fecha_nacimiento.original == (nacimiento or None)


def test_ajuste_por_posicion_respeta_encabezados_repetidos():
    fuente = b"Datos de ejemplo\n;Dato;Dato;Dato\n;Prueba;Ficticia;70001101\n"
    lectura = leer_inscritos(
        fuente, "csv", captacion=CAPTACION, fila_encabezado=2, mapeo={2: "nombre", 3: "nombre", 4: "telefono"}
    )
    assert lectura.inscritos[0].nombre_completo == "Prueba Ficticia"
    assert lectura.inscritos[0].telefono.une_contactos
    with pytest.raises(ErrorArchivo, match="solo|una sola"):
        leer_inscritos(
            fuente, "csv", captacion=CAPTACION, fila_encabezado=2, mapeo={2: "nombre", 3: "telefono", 4: "telefono"}
        )
