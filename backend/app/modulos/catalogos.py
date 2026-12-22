"""Resolución de valores de catálogo durante una importación (RN-43)."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.nucleo.texto import normalizar_texto

_TABLAS = {
    "carrera": "crm.carrera",
    "sede": "crm.sede",
    "linea": "crm.linea",
    "unidad_educativa": "crm.unidad_educativa",
    "medio_conocimiento": "crm.medio_conocimiento",
}
_SIN_VALOR = {"", "otros"}


@dataclass(frozen=True)
class ResolucionCatalogo:
    estado: Literal["exacta", "alias", "sin_valor", "ambigua", "desconocida"]
    ref_id: int | None = None


class ErrorAlias(ValueError):
    """La confirmación intenta registrar un alias inválido o contradictorio."""


class CatalogoImportacion:
    """Carga un tipo de catálogo una vez para revisar varias filas en la misma transacción."""

    def __init__(self, sesion: Session, tipo: str):
        if tipo not in _TABLAS:
            raise ErrorAlias("Tipo de catálogo no admitido.")
        self._sesion = sesion
        self._tipo = tipo
        self._tabla = _TABLAS[tipo]
        self._exactos: dict[str, list[int]] = defaultdict(list)
        self._ids: set[int] = set()
        for ref_id, nombre in sesion.execute(text(f"SELECT id, nombre FROM {self._tabla}")):
            self._exactos[normalizar_texto(nombre)].append(ref_id)
            self._ids.add(ref_id)

        filas = sesion.execute(
            text("SELECT texto_normalizado, ref_id FROM crm.alias_catalogo WHERE tipo = :tipo"),
            {"tipo": tipo},
        )
        self._alias = {normalizado: ref_id for normalizado, ref_id in filas}

    def resolver(self, valor: object) -> ResolucionCatalogo:
        """Devuelve una coincidencia exacta o un alias; la revisión de la fila decide el resto."""
        normalizado = normalizar_texto(valor)
        if normalizado in _SIN_VALOR:
            return ResolucionCatalogo("sin_valor")

        exactos = self._exactos.get(normalizado, [])
        if len(exactos) == 1:
            return ResolucionCatalogo("exacta", exactos[0])
        if exactos:
            return ResolucionCatalogo("ambigua")

        if normalizado in self._alias:
            ref_id = self._alias[normalizado]
            if ref_id is None:
                return ResolucionCatalogo("sin_valor")
            if ref_id in self._ids:
                return ResolucionCatalogo("alias", ref_id)
        return ResolucionCatalogo("desconocida")

    def confirmar_alias(self, valor: object, ref_id: int | None, creado_por: int) -> None:
        """Guarda la decisión explícita de una administradora en la transacción del importador."""
        normalizado = normalizar_texto(valor)
        if normalizado in _SIN_VALOR or normalizado in self._exactos:
            raise ErrorAlias("El texto está reservado o ya es un nombre del catálogo.")

        if ref_id is not None:
            destino = self._sesion.scalar(
                text(f"SELECT id FROM {self._tabla} WHERE id = :ref_id FOR KEY SHARE"),
                {"ref_id": ref_id},
            )
            if destino is None:
                raise ErrorAlias("El destino del alias no existe en este catálogo.")

        parametros = {"tipo": self._tipo, "texto": normalizado, "ref_id": ref_id, "autor": creado_por}
        insertado = self._sesion.scalar(
            text(
                "INSERT INTO crm.alias_catalogo (tipo, texto_normalizado, ref_id, creado_por) "
                "VALUES (:tipo, :texto, :ref_id, :autor) "
                "ON CONFLICT (tipo, texto_normalizado) DO NOTHING RETURNING id"
            ),
            parametros,
        )
        if insertado is None:
            existente = self._sesion.execute(
                text("SELECT ref_id FROM crm.alias_catalogo WHERE tipo = :tipo AND texto_normalizado = :texto"),
                parametros,
            ).one_or_none()
            if existente is None or existente.ref_id != ref_id:
                raise ErrorAlias("El texto ya tiene otro alias. Recarga la vista previa para revisarlo.")
        self._alias[normalizado] = ref_id
        if ref_id is not None:
            self._ids.add(ref_id)
