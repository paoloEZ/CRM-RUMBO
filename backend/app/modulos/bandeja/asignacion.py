"""Asignación automática de conversaciones (T-15)."""

from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.nucleo.config import obtener_config


def en_horario(sesion: Session, momento: datetime) -> bool:
    """Comprueba una franja de atención humana en la zona del entorno."""
    local = momento.astimezone(obtener_config().zona)
    return sesion.execute(
        text(
            """
            SELECT EXISTS (
                SELECT 1 FROM horario_atencion
                WHERE dia_semana = :dia AND hora_inicio <= :hora AND hora_fin > :hora
            ) AND NOT EXISTS (SELECT 1 FROM feriado WHERE fecha = :fecha)
            """
        ),
        {"dia": local.isoweekday(), "hora": local.time(), "fecha": local.date()},
    ).scalar_one()


def _bloquear_reparto(sesion: Session) -> None:
    # La decisión se toma después del commit anterior para ver la carga y la rotación al día.
    # El candado se libera al confirmar la transacción. No abarca llamadas externas.
    sesion.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('rumbo:asignacion-automatica', 0))"))


def _parametros(sesion: Session) -> dict:
    return dict(
        sesion.execute(
            text(
                """
                SELECT clave, valor FROM parametro
                WHERE clave IN ('asignacion.tope_por_operador', 'asignacion.continuidad_dias',
                                'asignacion.desborde_activo')
                """
            )
        )
        .tuples()
        .all()
    )


def _elegir_operador(sesion: Session, contacto_id: int, sede_id: int | None, ahora: datetime, parametros: dict):
    return sesion.execute(
        text(
            """
            WITH equipo AS (
                SELECT usuario_id FROM usuario_sede WHERE sede_id = :sede
            ), carga AS (
                SELECT operador_id, count(*) AS total
                FROM conversacion WHERE estado IN ('asignada', 'en_atencion')
                GROUP BY operador_id
            ), antecedente AS (
                SELECT operador_id
                FROM conversacion
                WHERE contacto_id = :contacto AND estado = 'cerrada' AND operador_id IS NOT NULL
                  AND cerrada_en <= :ahora
                  AND extract(epoch FROM (:ahora - cerrada_en)) <= CAST(:dias AS bigint) * 86400
                ORDER BY cerrada_en DESC, id DESC
                LIMIT 1
            ), lead_activo AS (
                SELECT ld.operador_ultimo_id AS operador_id
                FROM lead ld JOIN periodo p ON p.id = ld.periodo_id
                WHERE ld.contacto_id = :contacto AND ld.etapa NOT IN ('inscrito', 'perdido', 'en_espera')
                  AND ld.operador_ultimo_id IS NOT NULL
                  AND :fecha BETWEEN p.captacion_desde AND p.captacion_hasta
                ORDER BY p.captacion_desde DESC, ld.id DESC
                LIMIT 1
            ), candidatos AS (
                SELECT u.id, u.ultima_asignacion_en, coalesce(c.total, 0) AS carga,
                       CASE WHEN ac.operador_id IS NOT NULL THEN 0
                            WHEN la.operador_id IS NOT NULL THEN 1
                            WHEN e.usuario_id IS NOT NULL OR NOT EXISTS (SELECT 1 FROM equipo) THEN 2
                            ELSE 3 END AS preferencia
                FROM usuario u
                LEFT JOIN carga c ON c.operador_id = u.id
                LEFT JOIN equipo e ON e.usuario_id = u.id
                LEFT JOIN antecedente ac ON ac.operador_id = u.id
                LEFT JOIN lead_activo la ON la.operador_id = u.id
                WHERE u.activo
                  AND (u.rol = 'operador' OR (u.rol = 'administradora' AND u.recibe_asignaciones))
                  AND u.estado_disponibilidad = 'disponible'
                  AND u.ultima_senal_en > :ahora - interval '2 minutes' AND u.ultima_senal_en <= :ahora
                  AND coalesce(c.total, 0) < coalesce(u.tope_conversaciones, :tope)
            )
            SELECT id, CASE WHEN preferencia < 2 THEN 'continuidad'
                            WHEN preferencia = 2 THEN 'rotacion'
                            ELSE 'desborde' END AS motivo
            FROM candidatos
            WHERE preferencia < 3 OR :desborde
            ORDER BY preferencia, ultima_asignacion_en NULLS FIRST, carga, id
            LIMIT 1
            """
        ),
        {
            "contacto": contacto_id,
            "sede": sede_id,
            "ahora": ahora,
            "fecha": ahora.astimezone(obtener_config().zona).date(),
            "tope": parametros["asignacion.tope_por_operador"],
            "dias": parametros["asignacion.continuidad_dias"],
            "desborde": parametros["asignacion.desborde_activo"],
        },
    ).one_or_none()


def _registrar(sesion: Session, conversacion_id: int, operador_id: int, motivo: str, ahora: datetime) -> None:
    datos = {"id": conversacion_id, "operador": operador_id, "motivo": motivo, "ahora": ahora}
    sesion.execute(
        text(
            """
            UPDATE conversacion SET estado = 'asignada', operador_id = :operador, asignada_en = :ahora
            WHERE id = :id
            """
        ),
        datos,
    )
    sesion.execute(
        text(
            """
            INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo, inicio)
            VALUES (:id, :operador, :motivo, :ahora)
            """
        ),
        datos,
    )
    sesion.execute(
        text("UPDATE usuario SET ultima_asignacion_en = :ahora WHERE id = :operador"),
        datos,
    )


def asignar_conversacion(sesion: Session, conversacion_id: int, *, ahora: datetime | None = None) -> int | None:
    """Intenta asignar una conversación en cola dentro de la transacción del llamador."""
    _bloquear_reparto(sesion)
    ahora = ahora if ahora is not None else datetime.now(UTC)
    if not en_horario(sesion, ahora):
        return None
    conversacion = sesion.execute(
        text(
            """
            SELECT c.contacto_id, coalesce(l.sede_id, ld.sede_id) AS sede_id
            FROM conversacion c JOIN linea l ON l.id = c.linea_id
            LEFT JOIN lead ld ON ld.id = c.lead_id
            WHERE c.id = :id AND c.estado = 'en_cola'
            FOR UPDATE OF c
            """
        ),
        {"id": conversacion_id},
    ).one_or_none()
    if conversacion is None:
        return None

    operador = _elegir_operador(sesion, conversacion.contacto_id, conversacion.sede_id, ahora, _parametros(sesion))
    if operador is None:
        return None

    _registrar(sesion, conversacion_id, operador.id, operador.motivo, ahora)
    return operador.id
