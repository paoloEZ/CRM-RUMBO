"""Normalización de teléfonos (RN-30 v2).

Todo teléfono se guarda en E.164 (`+59171234567`). Primero se reconocen los
números que ya traen código de país (Bolivia, Brasil, Perú, Argentina, Chile,
Paraguay); después, los que no lo traen, según el país por defecto de la
importación. Cada resultado queda con un estado:

- `valido`: celular reconocido. El único que une contactos automáticamente.
- `probable`: tiene forma de teléfono pero no se puede asegurar. Va a revisión.
- `invalido`: formato no reconocido.
- `no_es_telefono`: identificador interno de 13 a 15 dígitos.
- `vacio`.

Viene del código de referencia del documento 06, probado con los Excel reales.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from typing import Literal

Estado = Literal["valido", "probable", "invalido", "no_es_telefono", "vacio"]
Pais = Literal["BO", "BR", "PE", "AR", "CL", "PY"]
PAISES: tuple[Pais, ...] = ("BO", "BR", "PE", "AR", "CL", "PY")


@dataclass(frozen=True)
class Telefono:
    original: str
    e164: str | None
    estado: Estado
    motivo: str
    pais: str | None = None

    @property
    def une_contactos(self) -> bool:
        return self.estado == "valido"


# (patrón sobre los dígitos con código de país, país, estado, motivo)
_CON_CODIGO: list[tuple[re.Pattern[str], str, Estado, str]] = [
    (re.compile(r"591[67]\d{7}"), "BO", "valido", "Celular de Bolivia"),
    (re.compile(r"591[234]\d{7}"), "BO", "probable", "Teléfono fijo de Bolivia (no suele tener WhatsApp)"),
    (re.compile(r"55[1-9]{2}9\d{8}"), "BR", "valido", "Celular de Brasil"),
    (re.compile(r"519\d{8}"), "PE", "valido", "Celular de Perú"),
    (re.compile(r"549\d{10}"), "AR", "valido", "Celular de Argentina"),
    (re.compile(r"569\d{8}"), "CL", "valido", "Celular de Chile"),
    (re.compile(r"5959[6-9]\d{7}"), "PY", "valido", "Celular de Paraguay"),
]

# Sin código de país, según el país por defecto: (patrón, código a anteponer, estado, motivo)
_SIN_CODIGO: dict[str, list[tuple[re.Pattern[str], str, Estado, str]]] = {
    "BO": [
        (re.compile(r"[67]\d{7}"), "591", "valido", "Celular de Bolivia sin código de país"),
        (re.compile(r"[234]\d{7}"), "591", "probable", "Teléfono fijo de Bolivia (no suele tener WhatsApp)"),
        # En una base boliviana, un DDD + 9 dígitos parece un celular de Brasil: se marca para revisar
        (re.compile(r"[1-9]{2}9\d{8}"), "55", "probable", "Parece un celular de Brasil sin código de país"),
    ],
    "BR": [(re.compile(r"[1-9]{2}9\d{8}"), "55", "valido", "Celular de Brasil sin código de país")],
    "PE": [(re.compile(r"9\d{8}"), "51", "valido", "Celular de Perú sin código de país")],
    "CL": [(re.compile(r"9\d{8}"), "56", "valido", "Celular de Chile sin código de país")],
    "PY": [(re.compile(r"9[6-9]\d{7}"), "595", "valido", "Celular de Paraguay sin código de país")],
    # En Argentina el celular se marca distinto según desde dónde se llame: se deja para revisar
    "AR": [(re.compile(r"\d{10}"), "549", "probable", "Parece un celular de Argentina sin código de país")],
}

_PAIS_POR_PREFIJO = {"591": "BO", "55": "BR", "51": "PE", "549": "AR", "56": "CL", "595": "PY"}
_SEPARADORES = re.compile(r"\s*(?:/|;|,|\by\b|\bo\b)\s*", re.IGNORECASE)
_CIENTIFICA = re.compile(r"^\d+(?:[.,]\d+)?[eE]\+?\d+$")


def _a_texto(valor: object) -> str:
    """Excel entrega a veces números como float (71234567.0) o en notación científica."""
    if valor is None:
        return ""
    if isinstance(valor, float):
        return str(int(valor)) if valor.is_integer() else str(valor)
    texto = str(valor).strip()
    if _CIENTIFICA.match(texto):
        try:
            return str(int(Decimal(texto.replace(",", "."))))
        except (InvalidOperation, ValueError):
            return texto
    return texto


def _uno(texto: str, pais: str) -> Telefono:
    tiene_mas = texto.startswith("+")
    digitos = re.sub(r"\D", "", texto)
    if not tiene_mas:
        digitos = digitos.lstrip("0")  # ceros de discado nacional o internacional (00)

    for patron, codigo_pais, estado, motivo in _CON_CODIGO:
        if patron.fullmatch(digitos):
            return Telefono(texto, "+" + digitos, estado, motivo, codigo_pais)

    if not tiene_mas:
        for patron, prefijo, estado, motivo in _SIN_CODIGO.get(pais, []):
            if patron.fullmatch(digitos):
                return Telefono(texto, "+" + prefijo + digitos, estado, motivo, _PAIS_POR_PREFIJO[prefijo])

    if 13 <= len(digitos) <= 15:
        return Telefono(texto, None, "no_es_telefono", "Identificador interno, no un número de teléfono")
    if tiene_mas and 8 <= len(digitos) <= 15:
        return Telefono(texto, "+" + digitos, "probable", "Número internacional con +, de un país no reconocido")
    return Telefono(texto, None, "invalido", f"Formato no reconocido ({len(digitos)} dígitos)")


def normalizar_telefono(valor: object, pais_por_defecto: str = "BO") -> Telefono:
    """Normaliza un valor de celda o de formulario. Si trae varios números, usa el primero que sirva."""
    if pais_por_defecto not in PAISES:
        raise ValueError(f"país por defecto no admitido: {pais_por_defecto}")
    original = _a_texto(valor)
    if not original:
        return Telefono(original, None, "vacio", "Sin teléfono")

    partes = [p for p in _SEPARADORES.split(original) if re.search(r"\d", p)]
    if len(partes) <= 1:
        return replace(_uno(original, pais_por_defecto), original=original)

    resultados = [_uno(p.strip(), pais_por_defecto) for p in partes]
    orden = {"valido": 0, "probable": 1, "no_es_telefono": 2, "invalido": 3, "vacio": 4}
    mejor = min(resultados, key=lambda r: orden[r.estado])
    return replace(mejor, original=original, motivo=f"{mejor.motivo} (la celda tenía {len(partes)} números; se usó el primero útil)")


def perfil_columna(valores: list[object], pais_por_defecto: str = "BO") -> dict[str, object]:
    """Regla de columna: si más de la mitad son identificadores internos, toda la columna es
    sospechosa y lo que tenga forma de teléfono pasa a `probable` (RN-30)."""
    resultados = [normalizar_telefono(v, pais_por_defecto) for v in valores if v not in (None, "")]
    total = len(resultados) or 1
    sospechosa = sum(r.estado == "no_es_telefono" for r in resultados) / total > 0.5
    if sospechosa:
        resultados = [
            replace(r, estado="probable", motivo="Columna con mayoría de identificadores internos: confirmar")
            if r.e164
            else r
            for r in resultados
        ]
    return {"columna_sospechosa": sospechosa, "resultados": resultados}
