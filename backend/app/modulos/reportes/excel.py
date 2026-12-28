"""Libro Excel con las mismas columnas y cifras que la pantalla P10."""

from datetime import date, time
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def _celda(hoja, valor, formato=None, encabezado=False):
    celda = WriteOnlyCell(hoja, value=valor)
    if isinstance(valor, str):
        # Las notas de jornada y los nombres son texto, incluso si empiezan por "=".
        celda.data_type = "s"
    if formato:
        celda.number_format = formato
    elif isinstance(valor, date):
        celda.number_format = "dd/mm/yyyy"
    elif isinstance(valor, time):
        celda.number_format = "hh:mm"
    if encabezado:
        celda.font = Font(color="FFFFFF", bold=True)
        celda.fill = PatternFill("solid", fgColor="3B37B0")
    return celda


def exportar(informe: dict) -> bytes:
    libro = Workbook(write_only=True)
    columnas = informe["columnas"]
    consolidado = informe["consolidado"]

    def tabla(nombre, esquema, filas, *, indicadores=False):
        hoja = libro.create_sheet(nombre)
        hoja.freeze_panes = "A2"
        for numero, (clave, titulo) in enumerate(esquema.items(), start=1):
            ancho = 44 if clave == "observaciones" else max(14, len(titulo) + 3)
            hoja.column_dimensions[get_column_letter(numero)].width = ancho
        hoja.append([_celda(hoja, titulo, encabezado=True) for titulo in esquema.values()])
        for fila in filas:
            celdas = []
            for clave in esquema:
                formato = None
                if indicadores and clave == "valor" and fila["porcentaje"]:
                    formato = "0.0%"
                elif clave == "antiguedad_horas":
                    formato = "0.0"
                celdas.append(_celda(hoja, fila[clave], formato))
            hoja.append(celdas)
        hoja.auto_filter.ref = f"A1:{get_column_letter(len(esquema))}{len(filas) + 1}"

    tabla("Diario", columnas["diario"], informe["diario"])
    tabla(
        "Consolidado",
        {"desde": "Desde", "hasta": "Hasta", **columnas["metricas"]},
        [{"desde": informe["desde"], "hasta": informe["hasta"], **consolidado["total"]}],
    )
    tabla("Por funcionario", {"funcionario": "Funcionario", **columnas["metricas"]}, consolidado["por_funcionario"])
    tabla("Por sede", {"sede": "Sede", **columnas["metricas"]}, consolidado["por_sede"])
    tabla("Indicadores", {"nombre": "Indicador", "valor": "Valor"}, informe["indicadores"], indicadores=True)
    tabla("Pendientes al cierre", columnas["pendientes"], informe["pendientes"])

    with BytesIO() as archivo:
        libro.save(archivo)
        return archivo.getvalue()
