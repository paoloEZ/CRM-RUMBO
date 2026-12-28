"""Escrituras de RN-32 y RN-40 dentro de la transacción del importador."""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.nucleo.texto import normalizar_texto

from .archivos import ErrorArchivo

_SIN_WHATSAPP = {
    "si",
    "1",
    "true",
    "x",
    "sin whatsapp",
    "no tiene whatsapp",
    "no cuenta con whatsapp",
    "numero equivocado",
    "telefono equivocado",
    "numero incorrecto",
}
_MODALIDADES = {
    "presencial": "presencial",
    "semipresencial": "semipresencial",
    "semi presencial": "semipresencial",
    "virtual": "virtual",
}


def _vacio(valor: Any) -> bool:
    return valor is None or isinstance(valor, str) and not valor.strip()


def completar_campos_vacios(sesion: Session, tabla: str, actual: Mapping, valores: dict) -> bool:
    cambios = {campo: valor for campo, valor in valores.items() if not _vacio(valor) and _vacio(actual[campo])}
    if not cambios:
        return False
    campos = ", ".join(f"{campo} = :{campo}" for campo in cambios)
    sesion.execute(text(f"UPDATE {tabla} SET {campos} WHERE id = :id"), {**cambios, "id": actual["id"]})
    return True


def _contacto(sesion: Session, telefono: str) -> tuple[Mapping, bool]:
    insertado = sesion.scalar(
        text(
            "INSERT INTO crm.contacto (telefono_e164) VALUES (:telefono) "
            "ON CONFLICT (telefono_e164) DO NOTHING RETURNING id"
        ),
        {"telefono": telefono},
    )
    # El teléfono también puede estar en un contacto fusionado. Los datos y la etiqueta van al vigente.
    actual = (
        sesion.execute(
            text(
                "WITH RECURSIVE vinculados AS ("
                " SELECT id, fusionado_en_id FROM crm.contacto WHERE telefono_e164 = :telefono"
                " UNION SELECT c.id, c.fusionado_en_id FROM crm.contacto c "
                "JOIN vinculados v ON c.id = v.fusionado_en_id"
                ") SELECT c.id, c.nombre, c.email, c.localidad, c.unidad_educativa_id, c.sin_whatsapp "
                "FROM crm.contacto c JOIN vinculados v USING (id) WHERE c.fusionado_en_id IS NULL FOR UPDATE OF c"
            ),
            {"telefono": telefono},
        )
        .mappings()
        .one_or_none()
    )
    if actual is None:
        raise ErrorArchivo("No se pudo identificar el contacto vigente de una fila. Vuelve a revisar el archivo.")
    return actual, insertado is not None


def _perfil(sesion: Session, contacto_id: int, nombre: str | None) -> bool:
    if not nombre or (nombre.isdecimal() and len(nombre) >= 13):
        return False
    identidades = (
        sesion.execute(
            text(
                "SELECT id, nombre_perfil FROM crm.contacto_identidad "
                "WHERE contacto_id = :id AND canal = 'whatsapp' ORDER BY id LIMIT 2 FOR UPDATE"
            ),
            {"id": contacto_id},
        )
        .mappings()
        .all()
    )
    if len(identidades) != 1:
        return False
    return completar_campos_vacios(sesion, "crm.contacto_identidad", identidades[0], {"nombre_perfil": nombre})


def _interes(sesion: Session, contacto_id: int, periodo_id: int, campania_id: int, valores: dict) -> bool:
    if not any(valor is not None for valor in valores.values()):
        return False
    parametros = {**valores, "contacto": contacto_id, "periodo": periodo_id, "campania": campania_id}
    nuevo = sesion.scalar(
        text(
            "INSERT INTO crm.lead (contacto_id, periodo_id, campania_origen_id, canal_origen, "
            "sede_id, carrera_id, modalidad, medio_conocimiento_id, linea_origen_id) "
            "VALUES (:contacto, :periodo, :campania, 'importacion', :sede_id, :carrera_id, :modalidad, "
            ":medio_conocimiento_id, :linea_origen_id) ON CONFLICT (contacto_id, periodo_id) DO NOTHING RETURNING id"
        ),
        parametros,
    )
    if nuevo is not None:
        return True
    actual = (
        sesion.execute(
            text(
                "SELECT id, sede_id, carrera_id, modalidad, medio_conocimiento_id, linea_origen_id, canal_origen "
                "FROM crm.lead WHERE contacto_id = :contacto AND periodo_id = :periodo FOR UPDATE"
            ),
            parametros,
        )
        .mappings()
        .one()
    )
    if actual["canal_origen"] != "importacion":
        valores = {**valores, "linea_origen_id": None}
    return completar_campos_vacios(sesion, "crm.lead", actual, valores)


def guardar_contacto(
    sesion: Session,
    telefono: str,
    campos: dict[str, str],
    catalogos: dict[str, int | None],
    periodo_id: int,
    campania_id: int,
    etiqueta_id: int,
) -> tuple[int, str]:
    actual, nuevo = _contacto(sesion, telefono)
    contacto_id = actual["id"]
    cambios = completar_campos_vacios(
        sesion,
        "crm.contacto",
        actual,
        {
            "nombre": campos.get("nombre"),
            "email": campos.get("correo"),
            "localidad": campos.get("localidad"),
            "unidad_educativa_id": catalogos.get("unidad_educativa"),
        },
    )

    if not actual["sin_whatsapp"] and normalizar_texto(campos.get("sin_whatsapp")) in _SIN_WHATSAPP:
        sesion.execute(text("UPDATE crm.contacto SET sin_whatsapp = true WHERE id = :id"), {"id": contacto_id})
        cambios = True

    perfil = _perfil(sesion, contacto_id, campos.get("perfil"))
    linea_id = catalogos.get("linea")
    sede_id = catalogos.get("sede")
    if linea_id is not None and "sede" not in campos and sede_id is None:
        sede_id = sesion.scalar(text("SELECT sede_id FROM crm.linea WHERE id = :id"), {"id": linea_id})
    interes = _interes(
        sesion,
        contacto_id,
        periodo_id,
        campania_id,
        {
            "sede_id": sede_id,
            "carrera_id": catalogos.get("carrera"),
            "modalidad": _MODALIDADES.get(normalizar_texto(campos.get("modalidad"))),
            "medio_conocimiento_id": catalogos.get("medio_conocimiento"),
            "linea_origen_id": linea_id,
        },
    )
    etiqueta = sesion.scalar(
        text(
            "INSERT INTO crm.contacto_etiqueta (contacto_id, etiqueta_id) VALUES (:contacto, :etiqueta) "
            "ON CONFLICT DO NOTHING RETURNING etiqueta_id"
        ),
        {"contacto": contacto_id, "etiqueta": etiqueta_id},
    )
    if nuevo:
        return contacto_id, "nuevo"
    return contacto_id, "actualizado" if cambios or perfil or interes or etiqueta is not None else "sin_cambios"
