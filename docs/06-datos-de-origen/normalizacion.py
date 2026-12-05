"""Normalización de teléfonos (propuesta RN-30 v2). Referencia histórica.

La versión en uso es backend/app/nucleo/telefonos.py (T-09): suma los seis países por
defecto, notación científica de Excel, prefijo 00 y celdas con varios números.
"""
import re
from dataclasses import dataclass

@dataclass
class Telefono:
    original: str
    e164: str | None
    estado: str        # valido | probable | invalido | no_es_telefono | vacio
    motivo: str

def normalizar_telefono(valor, pais_por_defecto: str = "BO") -> Telefono:
    orig = "" if valor is None else str(valor).strip()
    if isinstance(valor, float) and valor.is_integer():
        orig = str(int(valor))
    if not orig:
        return Telefono(orig, None, "vacio", "Sin teléfono")
    tiene_mas = orig.startswith("+")
    d = re.sub(r"\D", "", orig)
    d = d.lstrip("0") if not tiene_mas else d
    # Bolivia
    if re.fullmatch(r"591[67]\d{7}", d):
        return Telefono(orig, "+" + d, "valido", "Celular de Bolivia")
    if re.fullmatch(r"[67]\d{7}", d) and pais_por_defecto == "BO":
        return Telefono(orig, "+591" + d, "valido", "Celular de Bolivia sin código de país")
    if re.fullmatch(r"591[234]\d{7}", d) or (re.fullmatch(r"[234]\d{7}", d) and pais_por_defecto == "BO"):
        return Telefono(orig, "+591" + d[-8:], "probable", "Teléfono fijo de Bolivia (no tiene WhatsApp, salvo excepciones)")
    # Brasil: 55 + DDD (2) + celular 9 dígitos que empieza en 9
    if re.fullmatch(r"55[1-9]{2}9\d{8}", d):
        return Telefono(orig, "+" + d, "valido", "Celular de Brasil")
    # Perú: 51 + 9 + 8 dígitos
    if re.fullmatch(r"519\d{8}", d):
        return Telefono(orig, "+" + d, "valido", "Celular de Perú")
    # Argentina, Chile, Paraguay (celulares)
    if re.fullmatch(r"549\d{10}", d) or re.fullmatch(r"569\d{8}", d) or re.fullmatch(r"5959\d{8}", d):
        return Telefono(orig, "+" + d, "valido", "Celular de país vecino")
    if re.fullmatch(r"[1-9]{2}9\d{8}", d) and pais_por_defecto == "BR":
        return Telefono(orig, "+55" + d, "valido", "Celular de Brasil sin código de país")
    if re.fullmatch(r"[1-9]{2}9\d{8}", d) and pais_por_defecto == "BO" and not d.startswith("591"):
        return Telefono(orig, "+55" + d, "probable", "Parece celular de Brasil sin código de país (DDD + 9 dígitos)")
    # Identificadores internos que no son teléfonos (13 a 15 dígitos sin prefijo de país conocido)
    if 13 <= len(d) <= 15:
        return Telefono(orig, None, "no_es_telefono", "Identificador interno de WhatsApp, no un número de teléfono")
    if tiene_mas and 8 <= len(d) <= 15:
        return Telefono(orig, "+" + d, "probable", "Número internacional con +, sin validar el país")
    return Telefono(orig, None, "invalido", f"Formato no reconocido ({len(d)} dígitos)")

def normalizar_texto(t) -> str:
    """Para comparar nombres y catálogos: minúsculas, sin tildes, sin emojis ni signos, espacios simples."""
    import unicodedata
    if t is None: return ""
    t = unicodedata.normalize("NFKD", str(t))
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^A-Za-z0-9ñÑ ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def perfil_columna(valores, pais_por_defecto="BO") -> dict:
    """Regla por columna: si la mayoría no son teléfonos, toda la columna es sospechosa
    (p. ej. identificadores internos que por azar tienen forma de teléfono)."""
    res = [normalizar_telefono(v, pais_por_defecto) for v in valores if v not in (None, "")]
    n = len(res) or 1
    no_tel = sum(r.estado == "no_es_telefono" for r in res)
    sospechosa = no_tel / n > 0.5
    if sospechosa:
        res = [Telefono(r.original, r.e164, "probable" if r.e164 else r.estado,
                        "Columna con mayoría de identificadores internos: confirmar" if r.e164 else r.motivo) for r in res]
    return {"columna_sospechosa": sospechosa, "resultados": res}
