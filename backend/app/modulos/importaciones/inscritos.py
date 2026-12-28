"""Lector de informes de Plataforma (HU-30, RN-30, RN-44 y RN-46)."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from re import split
from typing import Literal

from app.nucleo.telefonos import Pais, Telefono
from app.nucleo.texto import normalizar_texto

from .archivos import ErrorArchivo, Fila, Formato, detectar_encabezado, leer_archivo, telefono_de_celda, texto

type CampoInscrito = Literal[
    "nombre",
    "ci",
    "telefono",
    "fecha_inscripcion",
    "fecha_nacimiento",
    "sexo",
    "sede",
    "carrera",
    "colegio",
    "localidad",
    "medio_conocimiento",
    "tipo_beca",
]

_ENCABEZADOS: dict[CampoInscrito, tuple[str, ...]] = {
    "nombre": ("nombre", "nombres", "apellido", "apellidos", "nombre completo", "nombres y apellidos"),
    "ci": ("ci", "c i", "carnet", "carnet de identidad", "cedula", "cedula de identidad"),
    "telefono": ("telefono", "telefono celular", "celular", "whatsapp", "telefono whatsapp"),
    "fecha_inscripcion": ("fecha inscripcion", "fecha de inscripcion"),
    "fecha_nacimiento": ("nacimiento", "fecha nacimiento", "fecha de nacimiento"),
    "sexo": ("sexo",),
    "sede": ("sede", "campus"),
    "carrera": ("carrera", "carerra"),
    "colegio": ("colegio", "colegio lugar", "unidad educativa"),
    "localidad": ("localidad", "lugar", "municipio"),
    "medio_conocimiento": ("como ha conocido la universidad", "como conocio la universidad", "medio de conocimiento"),
    "tipo_beca": ("tipo de beca", "tipo beca", "beca"),
}
_CAMPOS = {encabezado: campo for campo, nombres in _ENCABEZADOS.items() for encabezado in nombres}
_SEXO = {
    "f": "femenino",
    "femenino": "femenino",
    "mujer": "femenino",
    "m": "masculino",
    "masculino": "masculino",
    "hombre": "masculino",
    "prefiere no decir": "prefiere_no_decir",
}


@dataclass(frozen=True)
class Captacion:
    desde: date
    hasta: date
    referencia: date


@dataclass(frozen=True)
class FechaLeida:
    valor: date | None
    original: str | None
    dudosa: bool = False


@dataclass(frozen=True)
class InscritoLeido:
    fila: Fila
    nombre_completo: str
    nombre_normalizado: str
    ci: str | None
    telefono: Telefono
    fecha_inscripcion: FechaLeida
    fecha_nacimiento: FechaLeida
    sexo: str | None
    sede: str | None
    carrera: str | None
    colegio: str | None
    localidad: str | None
    medio_conocimiento: str | None
    tipo_beca: str | None


@dataclass(frozen=True)
class LecturaInscritos:
    hoja: str | None
    encabezado: Fila
    mapeo: dict[int, CampoInscrito]
    inscritos: list[InscritoLeido]
    filas_sin_nombre: list[Fila]


def normalizar_ci(valor: object) -> str | None:
    """Conserva los ceros y complementos del CI. Excel puede entregar un entero como decimal."""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return "".join(texto(valor).split()).upper() or None


def _puntaje(fila: Fila) -> tuple[int, int]:
    campos = [_CAMPOS.get(normalizar_texto(celda)) for celda in fila.celdas]
    reconocidos = set(campos) - {None}
    return len(reconocidos) + 2 * ("nombre" in reconocidos), campos.count("nombre")


def _mapear(encabezado: Fila, mapeo: dict[int, CampoInscrito] | None) -> dict[int, CampoInscrito]:
    if mapeo is None:
        mapeo = {}
        for posicion, valor in enumerate(encabezado.celdas, 1):
            campo = _CAMPOS.get(normalizar_texto(valor))
            if campo and (campo == "nombre" or campo not in mapeo.values()):
                mapeo[posicion] = campo
    if any(posicion < 1 or not texto(encabezado.valor(posicion)) for posicion in mapeo):
        raise ErrorArchivo("Selecciona columnas que tengan encabezado en la hoja de inscritos.")
    if any(cantidad > 1 for campo, cantidad in Counter(mapeo.values()).items() if campo != "nombre"):
        raise ErrorArchivo("Asocia una sola columna por campo. Los nombres y apellidos se pueden unir.")
    if "nombre" not in mapeo.values():
        raise ErrorArchivo("Asocia el nombre del inscrito a una columna.")
    return dict(sorted(mapeo.items()))


def _fecha(valor: object) -> FechaLeida:
    original = texto(valor)
    if not original:
        return FechaLeida(None, None)
    if isinstance(valor, datetime):
        return FechaLeida(valor.date(), original)
    if isinstance(valor, date):
        return FechaLeida(valor, original)
    for formato in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return FechaLeida(datetime.strptime(original, formato).date(), original)
        except ValueError:
            continue
    return FechaLeida(None, original, dudosa=True)


def _fechas(valores: dict[CampoInscrito, object], captacion: Captacion) -> tuple[FechaLeida, FechaLeida]:
    inscripcion = _fecha(valores.get("fecha_inscripcion"))
    if inscripcion.valor and not captacion.desde <= inscripcion.valor <= captacion.hasta:
        inscripcion = FechaLeida(None, inscripcion.original, dudosa=True)
    nacimiento = _fecha(valores.get("fecha_nacimiento"))
    if nacimiento.valor:
        fecha = inscripcion.valor or captacion.referencia
        nac = nacimiento.valor
        edad = fecha.year - nac.year - ((fecha.month, fecha.day) < (nac.month, nac.day))
        if not 12 <= edad <= 80:
            nacimiento = FechaLeida(None, nacimiento.original, dudosa=True)
    return inscripcion, nacimiento


def _inscrito(
    fila: Fila,
    mapeo: dict[int, CampoInscrito],
    captacion: Captacion,
    pais: Pais,
) -> InscritoLeido | None:
    nombres = []
    valores: dict[CampoInscrito, object] = {}
    for posicion, campo in mapeo.items():
        valor = fila.valor(posicion)
        if campo == "nombre":
            nombres.append(texto(valor))
        else:
            valores[campo] = valor
    nombre = " ".join(" ".join(nombres).split())
    normalizado = normalizar_texto(nombre)
    if not normalizado:
        return None

    colegio = texto(valores.get("colegio"))
    partes = split(r"\s+[-–—]\s+", colegio)
    localidad = texto(valores.get("localidad"))
    if len(partes) > 1:
        colegio, separada = " - ".join(partes[:-1]), partes[-1]
        localidad = localidad or separada
    inscripcion, nacimiento = _fechas(valores, captacion)
    return InscritoLeido(
        fila=fila,
        nombre_completo=nombre,
        nombre_normalizado=normalizado,
        ci=normalizar_ci(valores.get("ci")),
        telefono=telefono_de_celda(valores.get("telefono"), pais),
        fecha_inscripcion=inscripcion,
        fecha_nacimiento=nacimiento,
        sexo=_SEXO.get(normalizar_texto(valores.get("sexo"))),
        sede=texto(valores.get("sede")) or None,
        carrera=texto(valores.get("carrera")) or None,
        colegio=colegio or None,
        localidad=localidad or None,
        medio_conocimiento=texto(valores.get("medio_conocimiento")) or None,
        tipo_beca=texto(valores.get("tipo_beca")) or None,
    )


def leer_inscritos(
    datos: bytes,
    formato: Formato,
    *,
    captacion: Captacion,
    pais: Pais = "BO",
    hoja: str | None = None,
    fila_encabezado: int | None = None,
    mapeo: dict[int, CampoInscrito] | None = None,
) -> LecturaInscritos:
    archivo = leer_archivo(datos, formato, hoja, puntuar=_puntaje)
    if fila_encabezado is None:
        encabezado = detectar_encabezado(archivo.filas, _puntaje)
    else:
        encabezado = next((fila for fila in archivo.filas if fila.numero == fila_encabezado), None)
        if encabezado is None:
            raise ErrorArchivo("La fila de encabezados no existe o está vacía.")
    columnas = _mapear(encabezado, mapeo)
    inscritos = []
    filas_sin_nombre = []
    for fila in archivo.filas:
        if fila.numero > encabezado.numero:
            registro = _inscrito(fila, columnas, captacion, pais)
            if registro is None:
                filas_sin_nombre.append(fila)
            else:
                inscritos.append(registro)
    return LecturaInscritos(archivo.hoja, encabezado, columnas, inscritos, filas_sin_nombre)
