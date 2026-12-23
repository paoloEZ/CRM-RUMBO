"""Vista previa de T-10. Clasifica filas y prepara la revisión sin escribir en PostgreSQL."""

from collections import Counter
from dataclasses import asdict, dataclass
from json import dumps
from re import fullmatch
from typing import Final

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.catalogos import CatalogoImportacion, ResolucionCatalogo
from app.nucleo.telefonos import Pais, Telefono, normalizar_telefono
from app.nucleo.texto import normalizar_texto

from .archivos import Archivo, Campo, ErrorArchivo, Fila, campo_sugerido, detectar_encabezado, texto

_OPCIONES: Final = {
    "sede": "SELECT id, nombre, NULL AS contexto FROM crm.sede",
    "carrera": "SELECT id, nombre, NULL AS contexto FROM crm.carrera",
    "linea": (
        "SELECT l.id, l.nombre, concat_ws(' · ', l.canal, s.nombre) AS contexto "
        "FROM crm.linea l LEFT JOIN crm.sede s ON l.sede_id = s.id"
    ),
    "unidad_educativa": "SELECT id, nombre, localidad AS contexto FROM crm.unidad_educativa",
    "medio_conocimiento": "SELECT id, nombre, NULL AS contexto FROM crm.medio_conocimiento",
}


@dataclass(frozen=True)
class FilaPreparada:
    original: Fila
    valores: dict[str, str]
    telefono: Telefono | None
    resoluciones: dict[str, ResolucionCatalogo]


@dataclass(frozen=True)
class Preparacion:
    encabezado: Fila
    mapeo: dict[int, Campo]
    filas: list[FilaPreparada]
    catalogos: dict[str, CatalogoImportacion]
    opciones: dict[str, list[dict]]


def _encabezado(archivo: Archivo, fila_pedida: int | None) -> Fila:
    if fila_pedida is None:
        return detectar_encabezado(archivo.filas)
    fila = next((f for f in archivo.filas if f.numero == fila_pedida), None)
    if fila is None:
        raise ErrorArchivo("La fila de encabezados seleccionada está vacía o no existe.")
    return fila


def _mapeo(encabezado: Fila, mapeo: dict[int, Campo] | None) -> dict[int, Campo]:
    if mapeo is not None:
        if any(pos < 1 or not texto(encabezado.valor(pos)) for pos in mapeo):
            raise ErrorArchivo("Selecciona columnas de la fila de encabezados.")
        if any(cantidad > 1 for campo, cantidad in Counter(mapeo.values()).items() if campo != "nombre"):
            raise ErrorArchivo("Relaciona solo una columna por campo, excepto si quieres unir nombres y apellidos.")
        return dict(sorted(mapeo.items()))

    sugerido = {}
    for posicion, celda in enumerate(encabezado.celdas, start=1):
        campo = campo_sugerido(celda)
        if campo and (campo == "nombre" or campo not in sugerido.values()):
            sugerido[posicion] = campo
    return sugerido


def _telefono(valor: object, pais: Pais) -> Telefono:
    # Una notación científica con un exponente de miles nunca describe un teléfono.
    if isinstance(valor, str) and fullmatch(r"[\d.,]+[eE]\+?0*[1-9]\d{3,}", valor.strip()):
        return Telefono(valor, None, "invalido", "Formato de teléfono no reconocido")
    return normalizar_telefono(valor, pais)


def _opciones(sesion: Session, tipo: str) -> list[dict]:
    filas = sesion.execute(text(_OPCIONES[tipo] + " ORDER BY nombre, contexto, id")).mappings()
    return [dict(fila) for fila in filas]


def firma_encabezado(encabezado: Fila) -> list[list[int | str]]:
    return [[i, normalizar_texto(celda)] for i, celda in enumerate(encabezado.celdas, 1) if texto(celda)]


def _recordar_mapeo(sesion: Session, encabezado: Fila) -> dict[int, Campo] | None:
    mapeo = sesion.scalar(
        text(
            "SELECT mapeo_columnas->'campos' FROM crm.importacion "
            "WHERE tipo = 'base_contactos' AND estado = 'aplicada' "
            "AND mapeo_columnas->'firma' = CAST(:firma AS jsonb) ORDER BY id DESC LIMIT 1"
        ),
        {"firma": dumps(firma_encabezado(encabezado))},
    )
    return {int(pos): campo for pos, campo in mapeo.items()} if mapeo is not None else None


def preparar(
    sesion: Session,
    archivo: Archivo,
    pais: Pais,
    fila_pedida: int | None = None,
    mapeo_pedido: dict[int, Campo] | None = None,
) -> Preparacion:
    encabezado = _encabezado(archivo, fila_pedida)
    if mapeo_pedido is None:
        mapeo_pedido = _recordar_mapeo(sesion, encabezado)
    mapeo = _mapeo(encabezado, mapeo_pedido)
    posicion_telefono = next((pos for pos, campo in mapeo.items() if campo == "telefono"), None)
    campos_catalogo = {pos: campo for pos, campo in mapeo.items() if campo in _OPCIONES}
    catalogos = {tipo: CatalogoImportacion(sesion, tipo) for tipo in dict.fromkeys(campos_catalogo.values())}
    opciones: dict[str, list[dict]] = {}
    filas = []
    for fila in archivo.filas:
        if fila.numero <= encabezado.numero:
            continue
        valores = {}
        for pos, campo in mapeo.items():
            valor = texto(fila.valor(pos))
            if valor:
                valores[campo] = f"{valores[campo]} {valor}" if campo in valores else valor
        telefono = _telefono(fila.valor(posicion_telefono), pais) if posicion_telefono else None
        resoluciones = {tipo: catalogo.resolver(valores.get(tipo)) for tipo, catalogo in catalogos.items()}
        for tipo, resultado in resoluciones.items():
            if resultado.estado in {"ambigua", "desconocida"} and tipo not in opciones:
                opciones[tipo] = _opciones(sesion, tipo)
        filas.append(FilaPreparada(fila, valores, telefono, resoluciones))

    return Preparacion(encabezado, mapeo, filas, catalogos, opciones)


def candidatos_catalogo(preparacion: Preparacion, tipo: str, valor: str, estado: str) -> list[int]:
    normalizado = normalizar_texto(valor)
    return [
        opcion["id"]
        for opcion in preparacion.opciones[tipo]
        if estado != "ambigua" or normalizar_texto(opcion["nombre"]) == normalizado
    ]


def previsualizar(
    sesion: Session,
    archivo: Archivo,
    pais: Pais,
    fila_pedida: int | None = None,
    mapeo_pedido: dict[int, Campo] | None = None,
) -> dict:
    lote = preparar(sesion, archivo, pais, fila_pedida, mapeo_pedido)
    numeros = {fila.telefono.e164 for fila in lote.filas if fila.telefono and fila.telefono.une_contactos}
    existentes = (
        set(
            sesion.scalars(
                text("SELECT telefono_e164 FROM crm.contacto WHERE telefono_e164 = ANY(:numeros)"),
                {"numeros": list(numeros)},
            )
        )
        if numeros
        else set()
    )
    conteo = Counter()
    vistos = set()
    filas = []
    revisiones = []
    probables = []
    for fila in lote.filas:
        telefono = fila.telefono
        numero_fila = fila.original.numero
        if telefono is None:
            estado = "sin_mapeo"
        elif telefono.estado == "probable":
            estado = "revision_telefono"
            probables.append({"fila": numero_fila, **asdict(telefono)})
        elif not telefono.une_contactos:
            estado = "error_telefono"
        else:
            numero = telefono.e164
            estado = "duplicada" if numero in vistos else "existente" if numero in existentes else "nueva"
            vistos.add(numero)
        conteo[estado] += 1
        filas.append(
            {
                "numero": numero_fila,
                "nombre": fila.valores.get("nombre", ""),
                "telefono": asdict(telefono) if telefono else None,
                "estado": estado,
            }
        )

        if estado not in {"nueva", "existente", "revision_telefono"}:
            continue
        for tipo, resultado in fila.resoluciones.items():
            if resultado.estado not in {"ambigua", "desconocida"}:
                continue
            valor = fila.valores[tipo]
            revisiones.append(
                {
                    "fila": numero_fila,
                    "tipo": tipo,
                    "valor": valor,
                    "estado": resultado.estado,
                    "candidatos": candidatos_catalogo(lote, tipo, valor, resultado.estado)
                    if resultado.estado == "ambigua"
                    else None,
                    "requiere_telefono": estado == "revision_telefono",
                }
            )

    return {
        "hojas": archivo.hojas,
        "hoja": archivo.hoja,
        "fila_encabezado": lote.encabezado.numero,
        "columnas": [
            {"numero": i, "nombre": texto(celda), "campo": lote.mapeo.get(i)}
            for i, celda in enumerate(lote.encabezado.celdas, start=1)
            if texto(celda)
        ],
        "filas_total": len(filas),
        "conteo": conteo,
        "muestra": filas[:50],
        "revisiones": revisiones,
        "telefonos_probables": probables,
        "opciones": lote.opciones,
    }
