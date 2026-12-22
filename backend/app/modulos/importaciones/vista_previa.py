"""Vista previa de T-10. Clasifica filas y prepara la revisión sin escribir en PostgreSQL."""

from collections import Counter
from dataclasses import asdict
from re import fullmatch
from typing import Final

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.catalogos import CatalogoImportacion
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


def previsualizar(
    sesion: Session,
    archivo: Archivo,
    pais: Pais,
    fila_pedida: int | None = None,
    mapeo_pedido: dict[int, Campo] | None = None,
) -> dict:
    encabezado = _encabezado(archivo, fila_pedida)
    mapeo = _mapeo(encabezado, mapeo_pedido)
    posicion_telefono = next((pos for pos, campo in mapeo.items() if campo == "telefono"), None)
    campos_catalogo = {pos: campo for pos, campo in mapeo.items() if campo in _OPCIONES}
    catalogos = {tipo: CatalogoImportacion(sesion, tipo) for tipo in set(campos_catalogo.values())}
    opciones: dict[str, list[dict]] = {}
    numeros: set[str] = set()
    filas = []
    revisiones = []

    for fila in archivo.filas:
        if fila.numero <= encabezado.numero:
            continue
        nombre = " ".join(texto(fila.valor(pos)) for pos, campo in mapeo.items() if campo == "nombre").strip()
        telefono = _telefono(fila.valor(posicion_telefono), pais) if posicion_telefono else None
        filas.append({"numero": fila.numero, "nombre": nombre, "telefono": asdict(telefono) if telefono else None})
        if telefono and telefono.une_contactos and telefono.e164:
            numeros.add(telefono.e164)

        for posicion, tipo in campos_catalogo.items():
            valor = texto(fila.valor(posicion))
            resultado = catalogos[tipo].resolver(valor)
            if resultado.estado in {"ambigua", "desconocida"}:
                if tipo not in opciones:
                    opciones[tipo] = _opciones(sesion, tipo)
                candidatos = None
                if resultado.estado == "ambigua":
                    normalizado = normalizar_texto(valor)
                    candidatos = [x["id"] for x in opciones[tipo] if normalizar_texto(x["nombre"]) == normalizado]
                revisiones.append(
                    {
                        "fila": fila.numero,
                        "tipo": tipo,
                        "valor": valor,
                        "estado": resultado.estado,
                        "candidatos": candidatos,
                    }
                )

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
    for fila in filas:
        telefono = fila["telefono"]
        if telefono is None:
            estado = "sin_mapeo"
        elif telefono["estado"] == "probable":
            estado = "revision_telefono"
        elif telefono["estado"] != "valido":
            estado = "error_telefono"
        else:
            numero = telefono["e164"]
            estado = "duplicada" if numero in vistos else "existente" if numero in existentes else "nueva"
            vistos.add(numero)
        fila["estado"] = estado
        conteo[estado] += 1

    return {
        "hojas": archivo.hojas,
        "hoja": archivo.hoja,
        "fila_encabezado": encabezado.numero,
        "columnas": [
            {"numero": i, "nombre": texto(celda), "campo": mapeo.get(i)}
            for i, celda in enumerate(encabezado.celdas, start=1)
            if texto(celda)
        ],
        "filas_total": len(filas),
        "conteo": conteo,
        "muestra": filas[:50],
        "revisiones": revisiones,
        "opciones": opciones,
    }
