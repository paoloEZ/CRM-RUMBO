"""Asignación automática de conversaciones (T-15)."""

from collections import deque
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from app.modulos.bandeja.avisos import Aviso, notificar
from app.modulos.bandeja.horario import en_horario, vencimiento_en_horario
from app.nucleo.config import obtener_config

CARGA = """
    carga AS (
        SELECT operador_id, count(*) AS total
        FROM conversacion WHERE estado IN ('asignada', 'en_atencion')
        GROUP BY operador_id
    )
"""
_ELEGIBLES = f"""
    {CARGA}, elegibles AS (
        SELECT u.id, u.ultima_asignacion_en, coalesce(c.total, 0) AS carga
        FROM usuario u LEFT JOIN carga c ON c.operador_id = u.id
        WHERE u.activo
          AND (u.rol = 'operador' OR (u.rol = 'administradora' AND u.recibe_asignaciones))
          AND u.estado_disponibilidad = 'disponible'
          AND u.ultima_senal_en > :ahora - interval '2 minutes' AND u.ultima_senal_en <= :ahora
          AND coalesce(c.total, 0) < coalesce(u.tope_conversaciones, :tope)
    )
"""


def bloquear_reparto(sesion: Session) -> None:
    """Toma el candado antes de cambiar disponibilidad y llamar al reparto en la misma transacción."""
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
                                'asignacion.desborde_activo', 'asignacion.primera_respuesta_min')
                """
            )
        )
        .tuples()
        .all()
    )


def _elegir_operador(
    sesion: Session, conversacion: Row, ahora: datetime, parametros: dict, *, continuidad: bool
) -> Row | None:
    return sesion.execute(
        text(
            f"""
            WITH {_ELEGIBLES}, equipo AS (
                SELECT usuario_id FROM usuario_sede WHERE sede_id = :sede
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
                SELECT u.id, u.ultima_asignacion_en, u.carga,
                       CASE WHEN ac.operador_id IS NOT NULL THEN 0
                            WHEN la.operador_id IS NOT NULL THEN 1
                            WHEN e.usuario_id IS NOT NULL OR NOT EXISTS (SELECT 1 FROM equipo) THEN 2
                            ELSE 3 END AS preferencia
                FROM elegibles u
                LEFT JOIN equipo e ON e.usuario_id = u.id
                LEFT JOIN antecedente ac ON :continuidad AND ac.operador_id = u.id
                LEFT JOIN lead_activo la ON :continuidad AND la.operador_id = u.id
            )
            SELECT id, CASE WHEN preferencia < 2 THEN 'continuidad'
                            WHEN preferencia = 2 THEN 'rotacion'
                            ELSE 'desborde' END AS motivo
            FROM candidatos
            WHERE (preferencia < 3 OR :desborde) AND id IS DISTINCT FROM CAST(:excluido AS integer)
            ORDER BY preferencia, ultima_asignacion_en NULLS FIRST, carga, id
            LIMIT 1
            """
        ),
        {
            "contacto": conversacion.contacto_id,
            "sede": conversacion.sede_id,
            "excluido": conversacion.operador_excluido_id,
            "ahora": ahora,
            "fecha": ahora.astimezone(obtener_config().zona).date(),
            "tope": parametros["asignacion.tope_por_operador"],
            "dias": parametros["asignacion.continuidad_dias"],
            "desborde": parametros["asignacion.desborde_activo"],
            "continuidad": continuidad,
        },
    ).one_or_none()


def registrar_asignacion(
    sesion: Session,
    conversacion_id: int,
    operador_id: int,
    motivo: str,
    ahora: datetime,
    minutos: int,
    *,
    asignado_por: int | None = None,
    estado: str = "asignada",
) -> None:
    vence = vencimiento_en_horario(sesion, ahora, minutos) if estado == "asignada" else None
    datos = {
        "id": conversacion_id,
        "operador": operador_id,
        "motivo": motivo,
        "ahora": ahora,
        "vence": vence,
        "asignado_por": asignado_por,
        "estado": estado,
    }
    sesion.execute(
        text(
            """
            UPDATE conversacion SET estado = :estado, operador_id = :operador, asignada_en = :ahora,
                operador_excluido_id = NULL,
                primera_respuesta_vence_en = CASE WHEN primera_respuesta_en IS NULL THEN CAST(:vence AS timestamptz) END
            WHERE id = :id
            """
        ),
        datos,
    )
    sesion.execute(
        text(
            """
            INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo, inicio, asignado_por)
            VALUES (:id, :operador, :motivo, :ahora, :asignado_por)
            """
        ),
        datos,
    )
    sesion.execute(
        text("UPDATE usuario SET ultima_asignacion_en = :ahora WHERE id = :operador"),
        datos,
    )
    aviso = Aviso.REASIGNACION if motivo == "reasignacion_tiempo" else Aviso.ASIGNACION
    notificar(sesion, operador_id, aviso)


def finalizar_asignaciones(sesion: Session, ids: list[int], motivo: str, ahora: datetime) -> None:
    sesion.execute(
        text(
            """
            UPDATE conversacion_asignacion SET fin = :ahora, motivo_fin = :motivo
            WHERE conversacion_id = ANY(:ids) AND fin IS NULL
            """
        ),
        {"ids": ids, "motivo": motivo, "ahora": ahora},
    )


def devolver_por_desconexion(sesion: Session, ids: list[int], ahora: datetime) -> None:
    """Devuelve conversaciones bloqueadas por el llamador y cierra su asignación."""
    sesion.execute(
        text(
            """
            UPDATE conversacion SET estado = 'en_cola', operador_id = NULL, asignada_en = NULL,
                primera_respuesta_vence_en = NULL
            WHERE id = ANY(:ids)
            """
        ),
        {"ids": ids},
    )
    finalizar_asignaciones(sesion, ids, "desconexion", ahora)


def asignar_conversacion(
    sesion: Session, conversacion_id: int, *, ahora: datetime | None = None, continuidad: bool = True
) -> int | None:
    """Intenta asignar una conversación en cola dentro de la transacción del llamador."""
    bloquear_reparto(sesion)
    ahora = ahora if ahora is not None else datetime.now(UTC)
    if not en_horario(sesion, ahora):
        return None
    conversacion = sesion.execute(
        text(
            """
            SELECT c.contacto_id, c.operador_excluido_id, coalesce(l.sede_id, ld.sede_id) AS sede_id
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

    parametros = _parametros(sesion)
    operador = _elegir_operador(sesion, conversacion, ahora, parametros, continuidad=continuidad)
    if operador is None:
        return None

    motivo = "reasignacion_tiempo" if conversacion.operador_excluido_id is not None else operador.motivo
    registrar_asignacion(
        sesion, conversacion_id, operador.id, motivo, ahora, parametros["asignacion.primera_respuesta_min"]
    )
    return operador.id


def asignar_siguiente(
    sesion: Session, operador_id: int, *, ahora: datetime | None = None, omitir_conversacion: int | None = None
) -> int | None:
    """Intenta asignar una conversación de la cola a un operador con cupo (RN-07)."""
    bloquear_reparto(sesion)
    ahora = ahora if ahora is not None else datetime.now(UTC)
    if not en_horario(sesion, ahora):
        return None

    return _asignar_siguiente(sesion, operador_id, ahora, _parametros(sesion), omitir_conversacion)


def _asignar_siguiente(
    sesion: Session, operador_id: int, ahora: datetime, parametros: dict, omitir_conversacion: int | None = None
) -> int | None:
    siguiente = sesion.execute(
        text(
            f"""
            WITH {_ELEGIBLES}
            SELECT c.id, CASE WHEN c.operador_excluido_id IS NOT NULL THEN 'reasignacion_tiempo'
                              WHEN p.propia THEN 'rotacion' ELSE 'desborde' END AS motivo
            FROM conversacion c JOIN linea l ON l.id = c.linea_id
            LEFT JOIN lead ld ON ld.id = c.lead_id
            CROSS JOIN LATERAL (SELECT coalesce(l.sede_id, ld.sede_id) AS sede_id) s
            CROSS JOIN LATERAL (
                SELECT NOT EXISTS (SELECT 1 FROM usuario_sede WHERE sede_id = s.sede_id)
                    OR EXISTS (
                        SELECT 1 FROM usuario_sede WHERE sede_id = s.sede_id AND usuario_id = :operador
                    ) AS propia
            ) p
            WHERE c.estado = 'en_cola'
              AND c.id IS DISTINCT FROM CAST(:omitir AS bigint)
              AND c.operador_excluido_id IS DISTINCT FROM :operador
              AND EXISTS (SELECT 1 FROM elegibles WHERE id = :operador)
              AND (
                  p.propia OR (
                      :desborde AND NOT EXISTS (
                          SELECT 1 FROM elegibles e
                          JOIN usuario_sede t ON t.usuario_id = e.id WHERE t.sede_id = s.sede_id
                              AND e.id IS DISTINCT FROM c.operador_excluido_id
                      )
                  )
              )
            ORDER BY NOT p.propia, c.prioridad DESC, c.abierta_en, c.id
            LIMIT 1
            FOR UPDATE OF c
            """
        ),
        {
            "operador": operador_id,
            "omitir": omitir_conversacion,
            "ahora": ahora,
            "tope": parametros["asignacion.tope_por_operador"],
            "desborde": parametros["asignacion.desborde_activo"],
        },
    ).one_or_none()
    if siguiente is None:
        return None

    registrar_asignacion(
        sesion, siguiente.id, operador_id, siguiente.motivo, ahora, parametros["asignacion.primera_respuesta_min"]
    )
    return siguiente.id


def repartir_cola(sesion: Session, *, ahora: datetime) -> int:
    """Reparte un lote por RN-07 cuando hay atención, incluso al reabrir una franja."""
    bloquear_reparto(sesion)
    if not en_horario(sesion, ahora):
        return 0
    if not sesion.execute(text("SELECT EXISTS (SELECT 1 FROM conversacion WHERE estado = 'en_cola')")).scalar_one():
        return 0

    parametros = _parametros(sesion)
    operadores = deque(
        sesion.execute(
            text(f"WITH {_ELEGIBLES} SELECT id FROM elegibles ORDER BY ultima_asignacion_en NULLS FIRST, carga, id"),
            {"ahora": ahora, "tope": parametros["asignacion.tope_por_operador"]},
        ).scalars()
    )
    asignadas = 0
    while operadores and asignadas < 100:
        operador = operadores.popleft()
        if _asignar_siguiente(sesion, operador, ahora, parametros) is not None:
            asignadas += 1
            operadores.append(operador)
    return asignadas
