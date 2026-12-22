"""Confirma un archivo revisado. Una transacción registra filas, alias y contactos."""

from base64 import b64decode
from binascii import Error as ErrorBase64
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from json import dumps
from re import fullmatch
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.catalogos import ErrorAlias
from app.nucleo.telefonos import Pais
from app.nucleo.texto import normalizar_texto

from .archivos import MAX_ARCHIVO, Campo, ErrorArchivo, Formato, leer_archivo, texto
from .persistencia import guardar_contacto
from .vista_previa import FilaPreparada, Preparacion, candidatos_catalogo, firma_encabezado, preparar

MAX_BASE64 = (MAX_ARCHIVO + 2) // 3 * 4
MAX_CONFIRMACION = MAX_BASE64 + 4 * 1024**2
type Nombre = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]+$")
]
type TipoCatalogo = Literal["sede", "carrera", "linea", "unidad_educativa", "medio_conocimiento"]


class DecisionCatalogo(BaseModel):
    fila: PositiveInt
    tipo: TipoCatalogo
    ref_id: PositiveInt | None
    guardar_alias: bool = False


class Confirmacion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    archivo: str = Field(min_length=1, max_length=MAX_BASE64)
    huella: str = Field(pattern=r"^[0-9a-f]{64}$")
    nombre_archivo: Nombre
    formato: Formato
    pais: Pais = "BO"
    hoja: str | None = Field(default=None, max_length=100)
    fila_encabezado: PositiveInt = Field(le=32767)
    mapeo: dict[int, Campo] = Field(max_length=150)
    periodo_id: PositiveInt
    campania_id: PositiveInt | None = None
    campania_nueva: Nombre | None = None
    etiqueta: Nombre
    sede_id: PositiveInt | None = None
    unidad_educativa_id: PositiveInt | None = None
    responsable: Nombre | None = None
    decisiones: list[DecisionCatalogo] = Field(default_factory=list, max_length=25_000)
    telefonos_confirmados: set[PositiveInt] = Field(default_factory=set, max_length=5000)

    @model_validator(mode="after")
    def requiere_campania(self):
        if (self.campania_id is None) == (self.campania_nueva is None):
            raise ValueError("Selecciona una campaña o escribe el nombre de una nueva.")
        if "telefono" not in self.mapeo.values():
            raise ValueError("Relaciona una columna con el teléfono.")
        return self

    def contenido(self) -> bytes:
        try:
            datos = b64decode(self.archivo, validate=True)
        except (ErrorBase64, ValueError) as error:
            raise ErrorArchivo("Vuelve a seleccionar el archivo para confirmar.") from error
        if sha256(datos).hexdigest() != self.huella:
            raise ErrorArchivo("El archivo cambió desde la vista previa. Vuelve a leerlo.")
        return datos

    def clave(self) -> str:
        datos = self.model_dump(mode="json", exclude={"archivo", "decisiones", "telefonos_confirmados"})
        datos["decisiones"] = [
            decision.model_dump() for decision in sorted(self.decisiones, key=lambda d: (d.fila, d.tipo))
        ]
        datos["telefonos_confirmados"] = sorted(self.telefonos_confirmados)
        return sha256(dumps(datos, sort_keys=True).encode()).hexdigest()


@dataclass
class AplicacionFila:
    fila: FilaPreparada
    telefono: str | None
    catalogos: dict[str, int | None]
    resultado: str | None = None
    motivo: str | None = None
    contacto_id: int | None = None


def _propuestas(
    lote: Preparacion,
    datos: Confirmacion,
    usuario_id: int,
) -> list[AplicacionFila]:
    decisiones = {(decision.fila, decision.tipo): decision for decision in datos.decisiones}
    if len(decisiones) != len(datos.decisiones):
        raise ErrorArchivo("Hay decisiones repetidas para la misma fila y catálogo.")
    disponibles = {
        (fila.original.numero, tipo) for fila in lote.filas for tipo in fila.resoluciones if tipo in fila.valores
    }
    if not decisiones.keys() <= disponibles:
        raise ErrorArchivo("Las decisiones ya no corresponden al mapeo de columnas. Vuelve a generar la vista previa.")

    probables = {fila.original.numero for fila in lote.filas if fila.telefono and fila.telefono.estado == "probable"}
    if not datos.telefonos_confirmados <= probables:
        raise ErrorArchivo("Algunos teléfonos ya no corresponden a los pendientes de revisión.")
    filas = []
    vistos: set[str] = set()
    alias: dict[tuple[str, str], tuple[str, int | None]] = {}
    destinos: dict[tuple[str, str], set[int | None]] = {}

    for fila in lote.filas:
        numero = fila.original.numero
        telefono = fila.telefono
        e164 = telefono.e164 if telefono else None
        propuesta = AplicacionFila(fila, e164, {})
        filas.append(propuesta)
        if e164 is None or not fullmatch(r"\+[1-9][0-9]{7,14}", e164):
            propuesta.resultado, propuesta.motivo = "error", telefono.motivo if telefono else "Teléfono sin asociar."
            continue
        if not telefono.une_contactos and numero not in datos.telefonos_confirmados:
            propuesta.resultado, propuesta.motivo = "revision", "Teléfono probable pendiente de confirmación."
            continue
        if e164 in vistos:
            propuesta.resultado = "duplicado_en_archivo"
            continue
        vistos.add(e164)

        for tipo, resolucion in fila.resoluciones.items():
            decision = decisiones.get((numero, tipo))
            valor = fila.valores.get(tipo)
            if resolucion.estado in {"desconocida", "ambigua"}:
                if decision is None:
                    raise ErrorArchivo(f"Falta revisar el catálogo en la fila {numero}.")
                if decision.ref_id is not None and decision.ref_id not in candidatos_catalogo(
                    lote, tipo, valor, resolucion.estado
                ):
                    raise ErrorAlias(f"La opción elegida en la fila {numero} ya no está disponible.")
                clave = tipo, normalizar_texto(valor)
                destinos.setdefault(clave, set()).add(decision.ref_id)
                if decision.guardar_alias:
                    if resolucion.estado == "ambigua" or len(clave[1]) > 250:
                        raise ErrorAlias(
                            f"El texto de la fila {numero} admite una decisión para la fila. Quita la marca de alias."
                        )
                    alias[clave] = valor, decision.ref_id
                propuesta.catalogos[tipo] = decision.ref_id
            else:
                if decision is not None and decision.ref_id != resolucion.ref_id:
                    raise ErrorAlias(
                        f"Cambió la resolución del catálogo en la fila {numero}. Vuelve a revisar el archivo."
                    )
                propuesta.catalogos[tipo] = resolucion.ref_id

        if "sede" not in fila.valores:
            propuesta.catalogos["sede"] = datos.sede_id
        if "unidad_educativa" not in fila.valores:
            propuesta.catalogos["unidad_educativa"] = datos.unidad_educativa_id

    for clave, (valor, destino) in alias.items():
        if destinos[clave] != {destino}:
            raise ErrorAlias(
                "Un mismo alias tiene destinos distintos. Elige un destino común o desmarca Guardar alias."
            )
        tipo, _ = clave
        lote.catalogos[tipo].confirmar_alias(valor, destino, usuario_id)
    return filas


def _configurar(sesion: Session, datos: Confirmacion, autor: int) -> tuple[int, int]:
    opciones = (
        ("SELECT id FROM crm.periodo WHERE id = :id", datos.periodo_id, "El periodo seleccionado no existe."),
        ("SELECT id FROM crm.sede WHERE id = :id", datos.sede_id, "La sede seleccionada no existe."),
        (
            "SELECT id FROM crm.unidad_educativa WHERE id = :id",
            datos.unidad_educativa_id,
            "El colegio seleccionado no existe.",
        ),
        ("SELECT id FROM crm.campania WHERE id = :id", datos.campania_id, "La campaña seleccionada no existe."),
    )
    for consulta, seleccion, mensaje in opciones:
        if seleccion is not None and sesion.scalar(text(consulta), {"id": seleccion}) is None:
            raise ErrorArchivo(mensaje)
    campania = datos.campania_id
    if campania is None:
        campos = {"nombre": datos.campania_nueva, "autor": autor}
        campania = sesion.scalar(
            text(
                "INSERT INTO crm.campania (nombre, canal, creado_por) VALUES (:nombre, 'importacion', :autor) "
                "ON CONFLICT (nombre) DO NOTHING RETURNING id"
            ),
            campos,
        )
        if campania is None:
            campania = sesion.execute(text("SELECT id FROM crm.campania WHERE nombre = :nombre"), campos).scalar_one()
    campos = {"nombre": datos.etiqueta}
    etiqueta = sesion.scalar(
        text("INSERT INTO crm.etiqueta (nombre) VALUES (:nombre) ON CONFLICT (nombre) DO NOTHING RETURNING id"),
        campos,
    )
    if etiqueta is None:
        etiqueta = sesion.execute(text("SELECT id FROM crm.etiqueta WHERE nombre = :nombre"), campos).scalar_one()
    return campania, etiqueta


def _resumen(importacion_id: int, conteo: Counter) -> dict:
    return {
        "id": importacion_id,
        "filas_total": sum(conteo.values()),
        "nuevas": conteo["nuevo"],
        "actualizadas": conteo["actualizado"],
        "sin_cambios": conteo["sin_cambios"],
        "duplicadas": conteo["duplicado_en_archivo"],
        "errores": conteo["error"] + conteo["revision"],
    }


def confirmar(sesion: Session, datos: Confirmacion, autor: int) -> dict:
    contenido = datos.contenido()
    clave = datos.clave()
    # Serializa las confirmaciones y hace atómico el reintento sin agregar una migración.
    sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext('crm.importacion.base_contactos'))"))
    anterior = sesion.scalar(
        text(
            "SELECT id FROM crm.importacion WHERE creado_por = :autor AND tipo = 'base_contactos' "
            "AND estado = 'aplicada' AND mapeo_columnas->>'clave_confirmacion' = :clave LIMIT 1"
        ),
        {"autor": autor, "clave": clave},
    )
    if anterior is not None:
        conteo = Counter(
            dict(
                sesion.execute(
                    text(
                        "SELECT resultado, count(*) FROM crm.importacion_fila "
                        "WHERE importacion_id = :id GROUP BY resultado"
                    ),
                    {"id": anterior},
                )
                .tuples()
                .all()
            )
        )
        return _resumen(anterior, conteo)

    archivo = leer_archivo(contenido, datos.formato, datos.hoja)
    lote = preparar(sesion, archivo, datos.pais, datos.fila_encabezado, datos.mapeo)
    if not lote.filas:
        raise ErrorArchivo("No hay filas para importar después del encabezado.")
    filas = _propuestas(lote, datos, autor)
    campania, etiqueta = _configurar(sesion, datos, autor)
    metadatos = {
        "clave_confirmacion": clave,
        "campos": lote.mapeo,
        "firma": firma_encabezado(lote.encabezado),
        "encabezados": [texto(celda) for celda in lote.encabezado.celdas],
    }
    importacion = sesion.execute(
        text(
            "INSERT INTO crm.importacion (tipo, nombre_archivo, campania_id, periodo_id, pais_por_defecto, sede_id, "
            "unidad_educativa_id, responsable, etiqueta_id, hoja, fila_encabezado, columna_inicio, "
            "mapeo_columnas, creado_por) "
            "VALUES ('base_contactos', :archivo, :campania, :periodo, :pais, :sede, :colegio, :responsable, :etiqueta, "
            ":hoja, :fila, :columna, CAST(:mapeo AS jsonb), :autor) RETURNING id"
        ),
        {
            "archivo": datos.nombre_archivo,
            "campania": campania,
            "periodo": datos.periodo_id,
            "pais": datos.pais,
            "sede": datos.sede_id,
            "colegio": datos.unidad_educativa_id,
            "responsable": datos.responsable,
            "etiqueta": etiqueta,
            "hoja": archivo.hoja,
            "fila": lote.encabezado.numero,
            "columna": firma_encabezado(lote.encabezado)[0][0],
            "mapeo": dumps(metadatos),
            "autor": autor,
        },
    ).scalar_one()

    vistos: dict[str, int] = {}
    for fila in filas:
        if fila.resultado is None:
            fila.contacto_id, fila.resultado = guardar_contacto(
                sesion,
                fila.telefono,
                fila.fila.valores,
                fila.catalogos,
                datos.periodo_id,
                campania,
                etiqueta,
            )
            vistos[fila.telefono] = fila.contacto_id
        elif fila.resultado == "duplicado_en_archivo":
            fila.contacto_id = vistos[fila.telefono]

    sesion.execute(
        text(
            "INSERT INTO crm.importacion_fila (importacion_id, numero_fila, datos_originales, resultado, "
            "estado_telefono, mensaje_error, contacto_id) "
            "VALUES (:importacion, :fila, CAST(:original AS jsonb), :resultado, :estado_tel, :motivo, :contacto)"
        ),
        [
            {
                "importacion": importacion,
                "fila": f.fila.original.numero,
                "original": dumps(f.fila.original.celdas, default=str),
                "resultado": f.resultado,
                "estado_tel": f.fila.telefono.estado,
                "motivo": f.motivo,
                "contacto": f.contacto_id,
            }
            for f in filas
        ],
    )
    resumen = _resumen(importacion, Counter(fila.resultado for fila in filas))
    sesion.execute(
        text(
            "UPDATE crm.importacion SET estado = 'aplicada', aplicada_en = now(), filas_total = :filas_total, "
            "filas_nuevas = :nuevas, filas_actualizadas = :actualizadas, filas_error = :errores WHERE id = :id"
        ),
        resumen,
    )
    sesion.execute(
        text(
            "INSERT INTO crm.auditoria (usuario_id, accion, entidad, entidad_id, detalle) "
            "VALUES (:autor, 'importacion.aplicar', 'importacion', :id, CAST(:detalle AS jsonb))"
        ),
        {"autor": autor, "id": str(importacion), "detalle": dumps(resumen)},
    )
    return resumen
