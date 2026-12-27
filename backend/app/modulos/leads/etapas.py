"""Transiciones del lead y su historial en una misma transacción (RN-21, RN-22)."""

from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.nucleo.config import obtener_config

Etapa = Literal["nuevo", "calificado", "informado", "en_seguimiento", "derivado", "inscrito", "perdido", "en_espera"]
EtapaManual = Literal["informado", "en_seguimiento", "perdido"]
Origen = Literal["manual", "sistema", "ia"]
ACTIVAS = frozenset({"nuevo", "calificado", "informado", "en_seguimiento", "derivado"})
SALIDAS_REACTIVABLES = frozenset({"perdido", "en_espera"})
MANUALES: dict[EtapaManual, frozenset[str]] = {
    "informado": frozenset({"calificado"}),
    "en_seguimiento": frozenset({"nuevo", "calificado", "informado"}),
    "perdido": ACTIVAS,
}
AUTOMATICAS: dict[Etapa, frozenset[str]] = {
    "calificado": frozenset({"nuevo"}),
    "informado": MANUALES["informado"],
    "en_seguimiento": SALIDAS_REACTIVABLES,
    "derivado": ACTIVAS,
    "en_espera": ACTIVAS,
    "inscrito": ACTIVAS | SALIDAS_REACTIVABLES,
}

FECHA_BOLIVIA = "(statement_timestamp() AT TIME ZONE 'America/La_Paz')::date"
PERIODO_EN_FECHA = """
    SELECT id, codigo FROM periodo
    WHERE {fecha} BETWEEN captacion_desde AND captacion_hasta
    ORDER BY captacion_desde DESC, id DESC LIMIT 1
"""


class TransicionInvalida(ValueError):
    """El evento no puede cambiar el lead desde su estado actual."""


def registrar_historial(
    sesion: Session,
    lead_id: int,
    anterior: str | None,
    etapa: str,
    origen: Origen,
    ahora: datetime,
    usuario_id: int | None = None,
) -> None:
    sesion.execute(
        text(
            """
            INSERT INTO lead_etapa_historial (lead_id, etapa_anterior, etapa_nueva, origen, usuario_id, creado_en)
            VALUES (:lead, :anterior, :etapa, :origen, :usuario, :ahora)
            """
        ),
        {
            "lead": lead_id,
            "anterior": anterior,
            "etapa": etapa,
            "origen": origen,
            "usuario": usuario_id,
            "ahora": ahora,
        },
    )


def cambiar_etapa(
    sesion: Session,
    lead_id: int,
    etapa: Etapa,
    origen: Origen,
    *,
    usuario_id: int | None = None,
    motivo_id: int | None = None,
    detalle: str | None = None,
    inscrito_id: int | None = None,
    ahora: datetime | None = None,
) -> bool:
    """Aplica un cambio válido y deja el commit a cargo del llamador."""
    actual = sesion.execute(
        text(
            "SELECT etapa, inscrito_id, contacto_id, periodo_id, sede_id, carrera_id "
            "FROM lead WHERE id = :id FOR UPDATE"
        ),
        {"id": lead_id},
    ).one()
    if actual.etapa == etapa and (etapa != "inscrito" or actual.inscrito_id == inscrito_id):
        return False
    permitidas = MANUALES if origen == "manual" else AUTOMATICAS
    if actual.etapa not in permitidas.get(etapa, ()):
        raise TransicionInvalida("La etapa actual no permite ese cambio.")
    if etapa in ("calificado", "informado", "derivado") and (actual.sede_id is None or actual.carrera_id is None):
        raise TransicionInvalida("Registra la sede y la carrera de interés para avanzar a esa etapa.")
    if etapa == "perdido" and motivo_id is None:
        raise TransicionInvalida("Selecciona un motivo para marcar el lead como perdido.")
    if etapa == "inscrito" and not sesion.scalar(
        text(
            """
            SELECT EXISTS (SELECT 1 FROM inscrito WHERE id = :id AND contacto_id = :contacto
                AND periodo_id = :periodo AND estado_cruce IN ('automatico', 'manual'))
            """
        ),
        {"id": inscrito_id, "contacto": actual.contacto_id, "periodo": actual.periodo_id},
    ):
        raise TransicionInvalida("La inscripción debe estar cruzada con el mismo prospecto y periodo.")
    momento = ahora if ahora is not None else datetime.now(UTC)
    sesion.execute(
        text(
            """
            UPDATE lead SET etapa = :etapa, etapa_cambiada_en = :ahora,
                motivo_perdida_id = :motivo, motivo_perdida_detalle = :detalle, inscrito_id = :inscrito
            WHERE id = :lead
            """
        ),
        {
            "lead": lead_id,
            "etapa": etapa,
            "ahora": momento,
            "motivo": motivo_id if etapa == "perdido" else None,
            "detalle": detalle if etapa == "perdido" else None,
            "inscrito": inscrito_id if etapa == "inscrito" else None,
        },
    )
    registrar_historial(sesion, lead_id, actual.etapa, etapa, origen, momento, usuario_id)
    return True


def vincular_y_reactivar(sesion: Session, conversacion_id: int, contacto_id: int, recibido_en: datetime) -> None:
    """Vincula el lead de captación y reactiva la etapa del periodo del mensaje."""
    periodo_mensaje = PERIODO_EN_FECHA.format(fecha="CAST(:fecha AS date)")
    periodo_vigente = PERIODO_EN_FECHA.format(fecha=FECHA_BOLIVIA)
    lead = sesion.execute(
        text(
            f"""
            SELECT l.id, l.etapa, l.etapa_cambiada_en, vigente.id IS NOT NULL AS en_periodo_vigente
            FROM lead l JOIN ({periodo_mensaje}) mensaje ON mensaje.id = l.periodo_id
            LEFT JOIN ({periodo_vigente}) vigente ON vigente.id = l.periodo_id
            WHERE l.contacto_id = :contacto
            """
        ),
        {"contacto": contacto_id, "fecha": recibido_en.astimezone(obtener_config().zona).date()},
    ).one_or_none()
    if lead is None:
        return
    # Un mensaje atrasado puede dar el primer vínculo, pero no reemplazar uno existente.
    sesion.execute(
        text(
            """
            UPDATE conversacion SET lead_id = :lead
            WHERE id = :id AND lead_id IS DISTINCT FROM :lead
              AND (lead_id IS NULL OR :en_periodo_vigente)
            """
        ),
        {"lead": lead.id, "id": conversacion_id, "en_periodo_vigente": lead.en_periodo_vigente},
    )
    if lead.etapa in SALIDAS_REACTIVABLES and recibido_en > lead.etapa_cambiada_en:
        # Otra conversación del mismo contacto puede haber modificado el lead mientras llegaba el mensaje.
        actual = sesion.execute(
            text("SELECT etapa, etapa_cambiada_en FROM lead WHERE id = :id FOR UPDATE"), {"id": lead.id}
        ).one()
        if actual.etapa in SALIDAS_REACTIVABLES and recibido_en > actual.etapa_cambiada_en:
            cambiar_etapa(sesion, lead.id, "en_seguimiento", "sistema")
