"""Coincidencias exactas de inscritos, sin persistencia ni cambios de etapa (RN-41 y RN-42)."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from re import fullmatch
from typing import Literal

from app.nucleo.texto import normalizar_texto

from .inscritos import InscritoLeido, normalizar_ci

type Metodo = Literal["ci", "telefono", "nombre_fecha_nacimiento"]
type Identidad = tuple[Metodo, str | tuple[str, date]]


@dataclass(frozen=True)
class ContactoCruce:
    id: int
    nombre: str | None = None
    ci: str | None = None
    telefono_e164: str | None = None
    fecha_nacimiento: date | None = None


@dataclass(frozen=True)
class CruceInscrito:
    fila: int
    estado: Literal["automatico", "manual", "revision", "sin_coincidencia"]
    metodo: Metodo | Literal["nombre"] | None = None
    contacto_id: int | None = None
    candidatos: tuple[int, ...] = ()


def _identidades(
    ci: str | None,
    telefono: str | None,
    nombre: str,
    nacimiento: date | None,
) -> Iterator[Identidad]:
    if ci:
        yield "ci", ci
    if telefono:
        yield "telefono", telefono
    if nombre and nacimiento is not None:
        yield "nombre_fecha_nacimiento", (nombre, nacimiento)


def cruzar_inscritos(
    inscritos: Iterable[InscritoLeido],
    contactos_vigentes: Iterable[ContactoCruce],
) -> list[CruceInscrito]:
    """Evalúa las claves en orden, con los contactos vigentes que aporta el llamador."""
    indices: dict[Identidad, set[int]] = defaultdict(set)
    for contacto in contactos_vigentes:
        claves = _identidades(
            normalizar_ci(contacto.ci),
            contacto.telefono_e164,
            normalizar_texto(contacto.nombre),
            contacto.fecha_nacimiento,
        )
        for clave in claves:
            indices[clave].add(contacto.id)

    resultados = []
    for inscrito in inscritos:
        fila = inscrito.fila.numero
        telefono = inscrito.telefono.e164 if inscrito.telefono.une_contactos else None
        for clave in _identidades(
            inscrito.ci,
            telefono,
            inscrito.nombre_normalizado,
            inscrito.fecha_nacimiento.valor,
        ):
            candidatos = indices.get(clave)
            if not candidatos:
                continue
            metodo = clave[0]
            if len(candidatos) == 1:
                resultados.append(CruceInscrito(fila, "automatico", metodo, next(iter(candidatos))))
            else:
                resultados.append(CruceInscrito(fila, "revision", metodo, candidatos=tuple(sorted(candidatos))))
            break
        else:
            resultados.append(CruceInscrito(fila, "sin_coincidencia"))
    return resultados


def clave_reimportacion(inscrito: InscritoLeido, periodo_id: int) -> tuple[int, str, str] | tuple[int, str, str, str]:
    """Representa las claves de los dos índices únicos de inscritos (RN-42)."""
    if inscrito.ci:
        return periodo_id, "ci", inscrito.ci
    telefono = telefono_registrable(inscrito)
    return periodo_id, "telefono_nombre", telefono or "", inscrito.nombre_normalizado


def telefono_registrable(inscrito: InscritoLeido) -> str | None:
    """Guarda el número del informe. La condición de cruce automático sigue siendo RN-30."""
    telefono = inscrito.telefono.e164
    return telefono if telefono and fullmatch(r"\+[1-9][0-9]{7,14}", telefono) else None
