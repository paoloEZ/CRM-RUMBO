"""Lectura de CSV y Excel con números de fila y columnas originales (RN-44)."""

from collections.abc import Callable, Iterator
from csv import Error as ErrorCSV
from csv import reader
from dataclasses import dataclass
from io import BytesIO, StringIO
from itertools import islice
from re import fullmatch
from typing import Literal
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from app.nucleo.telefonos import Pais, Telefono, normalizar_telefono
from app.nucleo.texto import normalizar_texto

MAX_ARCHIVO = 5 * 1024**2
MAX_XML = 40 * 1024**2
MAX_FILAS = 5000
MAX_COLUMNAS = 150
FILAS_BUSQUEDA = 40

type Formato = Literal["csv", "xlsx"]
type Campo = Literal[
    "telefono",
    "nombre",
    "perfil",
    "correo",
    "sede",
    "carrera",
    "linea",
    "unidad_educativa",
    "medio_conocimiento",
    "localidad",
    "modalidad",
    "sin_whatsapp",
]

_ENCABEZADOS: dict[Campo, tuple[str, ...]] = {
    "telefono": ("telefono", "celular", "telefono celular", "numero de contacto", "whatsapp", "telefono whatsapp"),
    "nombre": ("nombre", "nombres", "apellido", "apellidos", "nombre completo", "nombres y apellidos"),
    "perfil": ("perfil de whatsapp", "nombre de perfil", "nombre de whatsapp", "nombre de perfil de whatsapp"),
    "correo": ("correo", "correo electronico", "email", "e mail"),
    "sede": ("sede", "campus"),
    "carrera": ("carrera", "carrera de interes"),
    "linea": ("linea", "linea de whatsapp"),
    "unidad_educativa": ("colegio", "unidad educativa"),
    "medio_conocimiento": ("medio", "medio de conocimiento", "como nos conocio"),
    "localidad": ("localidad", "ciudad", "municipio"),
    "modalidad": ("modalidad",),
    "sin_whatsapp": ("sin whatsapp", "no tiene whatsapp", "numero equivocado"),
}
_CAMPOS = {encabezado: campo for campo, nombres in _ENCABEZADOS.items() for encabezado in nombres}


class ErrorArchivo(ValueError):
    """El archivo no se puede previsualizar con la configuración elegida."""


@dataclass(frozen=True)
class Fila:
    numero: int
    celdas: tuple[object, ...]

    def valor(self, columna: int) -> object:
        return self.celdas[columna - 1] if columna <= len(self.celdas) else None


@dataclass(frozen=True)
class Archivo:
    filas: list[Fila]
    hojas: list[str]
    hoja: str | None = None


type PuntuarEncabezado = Callable[[Fila], tuple[int, int]]


def texto(valor: object) -> str:
    return "" if valor is None else str(valor).strip()


def telefono_de_celda(valor: object, pais: Pais) -> Telefono:
    # Una notación científica con un exponente de miles nunca describe un teléfono.
    if isinstance(valor, str) and fullmatch(r"[\d.,]+[eE]\+?0*[1-9]\d{3,}", valor.strip()):
        return Telefono(valor, None, "invalido", "Formato de teléfono no reconocido")
    return normalizar_telefono(valor, pais)


def campo_sugerido(valor: object) -> Campo | None:
    return _CAMPOS.get(normalizar_texto(valor))


def _puntaje(fila: Fila) -> tuple[int, int]:
    campos = [campo for celda in fila.celdas if (campo := campo_sugerido(celda))]
    return len(set(campos)) + int("telefono" in campos), len(campos)


def detectar_encabezado(filas: list[Fila], puntuar: PuntuarEncabezado = _puntaje) -> Fila:
    return max(filas[:FILAS_BUSQUEDA], key=puntuar)


def _filas_csv(contenido: str, separador: str) -> Iterator[Fila]:
    lector = reader(StringIO(contenido, newline=""), delimiter=separador, strict=True)
    inicio = 1
    for celdas in lector:
        yield Fila(inicio, tuple(celdas))
        inicio = lector.line_num + 1


def _sep_csv(contenido: str, puntuar: PuntuarEncabezado) -> str:
    candidatos = []
    for separador in (",", ";", "\t"):
        try:
            muestra = list(islice(_filas_csv(contenido, separador), FILAS_BUSQUEDA))
        except ErrorCSV:
            continue
        if muestra:
            encabezado = detectar_encabezado(muestra, puntuar)
            candidatos.append((puntuar(encabezado), max(len(fila.celdas) for fila in muestra), separador))
    if not candidatos:
        raise ErrorArchivo("No se encontró una tabla CSV válida.")
    return max(candidatos, key=lambda candidato: candidato[:2])[2]


def _limitar(filas: Iterator[Fila]) -> list[Fila]:
    resultado = []
    for fila in filas:
        if len(fila.celdas) > MAX_COLUMNAS:
            raise ErrorArchivo(f"La tabla admite hasta {MAX_COLUMNAS} columnas.")
        if any(texto(celda) for celda in fila.celdas):
            resultado.append(fila)
            if len(resultado) > MAX_FILAS:
                raise ErrorArchivo(f"La tabla admite hasta {MAX_FILAS} filas con datos.")
    return resultado


def _leer_csv(datos: bytes, puntuar: PuntuarEncabezado) -> Archivo:
    try:
        contenido = datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        contenido = datos.decode("cp1252", errors="replace")
    if "\x00" in contenido:
        raise ErrorArchivo("El archivo CSV debe estar guardado como texto en UTF-8 o Windows-1252.")
    try:
        return Archivo(_limitar(_filas_csv(contenido, _sep_csv(contenido, puntuar))), [])
    except ErrorCSV as error:
        raise ErrorArchivo("No se pudo leer el CSV. Revisa los separadores y las comillas.") from error


def _recortar_excel(filas: Iterator[tuple[object, ...]]) -> Iterator[Fila]:
    # openpyxl rellena las celdas hasta max_col. Conserva solo hasta la última ocupada.
    for numero, celdas in enumerate(filas, start=1):
        if numero > 100_000:
            raise ErrorArchivo("La hoja supera el rango de 100 000 filas de Excel.")
        fin = next((i for i in range(len(celdas), 0, -1) if celdas[i - 1] is not None), 0)
        yield Fila(numero, celdas[:fin])


def _leer_xlsx(datos: bytes, hoja: str | None) -> Archivo:
    buffer = BytesIO(datos)
    try:
        with ZipFile(buffer) as zip_excel:
            if sum(entrada.file_size for entrada in zip_excel.infolist()) > MAX_XML:
                raise ErrorArchivo("El contenido del Excel supera el tamaño admitido.")
        libro = load_workbook(buffer, read_only=True, data_only=True, keep_links=False)
        try:
            hojas = [pagina.title for pagina in libro.worksheets if pagina.sheet_state == "visible"]
            if hoja is not None and hoja not in hojas:
                raise ErrorArchivo("Selecciona una hoja visible del Excel.")
            for elegida in [hoja] if hoja is not None else hojas:
                pagina = libro[elegida]
                if pagina.max_column is not None and pagina.max_column > MAX_COLUMNAS:
                    raise ErrorArchivo(f"La tabla admite hasta {MAX_COLUMNAS} columnas.")
                pagina.reset_dimensions()
                filas = _limitar(_recortar_excel(pagina.iter_rows(max_col=MAX_COLUMNAS + 1, values_only=True)))
                if filas:
                    return Archivo(filas, hojas, elegida)
            raise ErrorArchivo("El Excel no tiene datos en las hojas seleccionadas.")
        finally:
            libro.close()
    except ErrorArchivo:
        raise
    except (BadZipFile, DefusedXmlException, InvalidFileException, KeyError, OSError, ParseError, ValueError) as error:
        raise ErrorArchivo("No se pudo leer el archivo Excel (.xlsx).") from error


def leer_archivo(
    datos: bytes, formato: Formato, hoja: str | None = None, *, puntuar: PuntuarEncabezado = _puntaje
) -> Archivo:
    if not datos or len(datos) > MAX_ARCHIVO:
        raise ErrorArchivo("El archivo debe contener datos y pesar como máximo 5 MiB.")
    archivo = _leer_csv(datos, puntuar) if formato == "csv" else _leer_xlsx(datos, hoja)
    if not archivo.filas:
        raise ErrorArchivo("El archivo no tiene filas con datos.")
    return archivo
