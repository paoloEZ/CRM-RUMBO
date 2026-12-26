"""Alcance de la bandeja y permisos de las acciones manuales."""

from pydantic import BaseModel
from sqlalchemy.engine import RowMapping

from app.nucleo.autenticacion import UsuarioActual

ACTIVA = "cv.estado IN ('en_cola', 'asignada', 'en_atencion', 'esperando_prospecto')"
PROPIA_ACTIVA = f"cv.operador_id = :usuario AND {ACTIVA}"
FICHA_EDITABLE = f"({PROPIA_ACTIVA}) OR (:administradora AND {ACTIVA})"
SEDE_CONVERSACION = "coalesce(l.sede_id, ld.sede_id)"
ALCANCE_COLA = f"""
    :administradora OR {SEDE_CONVERSACION} IS NULL
    OR EXISTS (SELECT 1 FROM usuario_sede us
               WHERE us.usuario_id = :usuario AND us.sede_id = {SEDE_CONVERSACION})
    OR EXISTS (SELECT 1 FROM parametro
               WHERE clave = 'asignacion.desborde_activo' AND valor = 'true'::jsonb)
"""
COLA_VISIBLE = f"cv.estado = 'en_cola' AND ({ALCANCE_COLA})"
VENCIDA = """
    cv.estado = 'asignada' AND cv.primera_respuesta_en IS NULL
    AND cv.primera_respuesta_vence_en <= statement_timestamp()
"""
AJENA_VISIBLE = f"({ACTIVA} AND :administradora) OR ({VENCIDA})"
DATOS_ACCIONES = f"""
    cv.estado, cv.operador_id, cv.operador_excluido_id, ct.tipo AS tipo_contacto,
    ({ALCANCE_COLA}) AS alcance_cola, coalesce(({VENCIDA}), false) AS vencida,
    (ld.contacto_id = cv.contacto_id AND ld.sede_id IS NOT NULL AND ld.carrera_id IS NOT NULL) AS lead_completo,
    concat_ws(':', cv.estado, coalesce(cv.operador_id, 0), coalesce((
        SELECT max(h.id) FROM conversacion_asignacion h WHERE h.conversacion_id = cv.id
    ), 0)) AS revision_acciones
"""
FALTA_FICHA = "Para cerrar como resuelta, registra la sede y la carrera de interés del lead de esta conversación."


class AccionesDisponibles(BaseModel):
    revision: str
    en_cola: bool
    tomar: str | None
    transferir: str | None
    cerrar: str | None
    resuelta: str | None


def acceso(usuario: UsuarioActual) -> dict:
    return {"usuario": usuario.id, "administradora": usuario.rol == "administradora"}


def motivo_no_tomar(fila: RowMapping, usuario: UsuarioActual) -> str | None:
    if fila["estado"] == "cerrada":
        return "Esta conversación ya se cerró."
    if fila["operador_id"] == usuario.id:
        return "Esta conversación ya está asignada a ti."
    if usuario.rol == "administradora" or fila["vencida"]:
        return None
    if fila["estado"] != "en_cola":
        return "Solo puedes tomar conversaciones en cola o con la primera respuesta vencida."
    if not fila["alcance_cola"]:
        return "Esta conversación está en la cola de otra sede y el desborde está desactivado."
    if fila["operador_excluido_id"] == usuario.id:
        return "Tras vencer el plazo, el siguiente turno corresponde a otro operador."
    return None


def acciones_disponibles(fila: RowMapping, usuario: UsuarioActual) -> AccionesDisponibles:
    gestionar = fila["estado"] != "cerrada" and (fila["operador_id"] == usuario.id or usuario.rol == "administradora")
    return AccionesDisponibles(
        revision=fila["revision_acciones"],
        en_cola=fila["estado"] == "en_cola",
        tomar=motivo_no_tomar(fila, usuario),
        transferir=None if gestionar else "Solo puedes transferir conversaciones asignadas a ti.",
        cerrar=None if gestionar else "Solo puedes cerrar conversaciones asignadas a ti.",
        resuelta=FALTA_FICHA if fila["tipo_contacto"] == "prospecto" and not fila["lead_completo"] else None,
    )
