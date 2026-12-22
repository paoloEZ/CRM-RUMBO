"""Operaciones de los temporizadores de bandeja (T-16)."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.bandeja.asignacion import bloquear_reparto, repartir_cola
from app.modulos.bandeja.avisos import Aviso, notificar
from app.modulos.bandeja.horario import vencimiento_en_horario
from app.nucleo.bd import obtener_motor

INTERVALO_SEGUNDOS = 60
registro = logging.getLogger("rumbo.temporizadores")


def cerrar_por_inactividad(sesion: Session, *, ahora: datetime | None = None) -> int:
    """Cierra un lote de conversaciones inactivas y devuelve cuántas cerró (RN-15)."""
    bloquear_reparto(sesion)
    ahora = (ahora if ahora is not None else datetime.now(UTC)).astimezone(UTC)
    horas = sesion.execute(text("SELECT valor FROM parametro WHERE clave = 'cierre.inactividad_horas'")).scalar_one()
    try:
        corte = ahora - timedelta(hours=horas)
    except OverflowError:
        # La espera configurada supera todo el intervalo representable para un entrante.
        return 0

    cerradas = sesion.execute(
        text(
            """
            WITH pendientes AS (
                SELECT id FROM conversacion
                WHERE estado = 'esperando_prospecto' AND ultimo_entrante_en <= :corte
                ORDER BY ultimo_entrante_en, id LIMIT 100
                FOR UPDATE SKIP LOCKED
            )
            UPDATE conversacion c SET
                estado = 'cerrada', cerrada_en = :ahora, motivo_cierre = 'sin_respuesta', cerrada_por = NULL
            FROM pendientes p
            WHERE c.id = p.id
            RETURNING c.id, c.lead_id, c.operador_id
            """
        ),
        {"corte": corte, "ahora": ahora},
    ).all()
    if not cerradas:
        return 0

    sesion.execute(
        text(
            """
            UPDATE conversacion_asignacion SET fin = :ahora, motivo_fin = 'cierre'
            WHERE conversacion_id = ANY(:ids) AND fin IS NULL
            """
        ),
        {"ids": [c.id for c in cerradas], "ahora": ahora},
    )
    leads = sorted({c.lead_id for c in cerradas if c.lead_id is not None})
    if leads:
        sesion.execute(
            text(
                """
                WITH activas AS (
                    SELECT id, etapa FROM lead
                    WHERE id = ANY(:ids) AND etapa NOT IN ('inscrito', 'perdido', 'en_espera')
                    ORDER BY id FOR UPDATE
                ), cambios AS (
                    UPDATE lead l SET etapa = 'en_espera', etapa_cambiada_en = :ahora
                    FROM activas a WHERE l.id = a.id
                    RETURNING l.id, a.etapa
                )
                INSERT INTO lead_etapa_historial (lead_id, etapa_anterior, etapa_nueva, origen, creado_en)
                SELECT id, etapa, 'en_espera', 'sistema', :ahora FROM cambios
                """
            ),
            {"ids": leads, "ahora": ahora},
        )
    for operador in sorted({c.operador_id for c in cerradas}):
        notificar(sesion, operador, Aviso.CIERRE)
    return len(cerradas)


def _iniciar_plazos_anteriores(sesion: Session) -> None:
    """Completa el plazo de asignaciones anteriores al despliegue de T-16."""
    anteriores = sesion.execute(
        text(
            """
            SELECT id, coalesce(asignada_en, abierta_en) AS inicio
            FROM conversacion WHERE estado = 'asignada'
              AND primera_respuesta_en IS NULL AND primera_respuesta_vence_en IS NULL
            ORDER BY coalesce(asignada_en, abierta_en), id LIMIT 100
            FOR UPDATE SKIP LOCKED
            """
        )
    ).all()
    if not anteriores:
        return

    minutos = sesion.execute(
        text("SELECT valor FROM parametro WHERE clave = 'asignacion.primera_respuesta_min'")
    ).scalar_one()
    plazos = [
        {"id": anterior.id, "vence": vencimiento_en_horario(sesion, anterior.inicio, minutos)}
        for anterior in anteriores
    ]
    aplicables = [plazo for plazo in plazos if plazo["vence"] is not None]
    if aplicables:
        sesion.execute(
            text("UPDATE conversacion SET primera_respuesta_vence_en = :vence WHERE id = :id"),
            aplicables,
        )


def _devolver_vencidas(sesion: Session, ahora: datetime) -> int:
    vencidas = sesion.execute(
        text(
            """
            WITH vencidas AS (
                SELECT id, operador_id FROM conversacion
                WHERE estado = 'asignada' AND primera_respuesta_en IS NULL
                  AND primera_respuesta_vence_en <= :ahora
                ORDER BY primera_respuesta_vence_en, id LIMIT 100
                FOR UPDATE SKIP LOCKED
            )
            UPDATE conversacion c SET estado = 'en_cola', prioridad = 1,
                operador_excluido_id = c.operador_id, operador_id = NULL, asignada_en = NULL,
                primera_respuesta_vence_en = NULL, reasignaciones = least(c.reasignaciones + 1, 32767)
            FROM vencidas v WHERE c.id = v.id
            RETURNING c.id, v.operador_id
            """
        ),
        {"ahora": ahora},
    ).all()
    if vencidas:
        sesion.execute(
            text(
                """
                UPDATE conversacion_asignacion SET fin = :ahora, motivo_fin = 'reasignacion_tiempo'
                WHERE conversacion_id = ANY(:ids) AND fin IS NULL
                """
            ),
            {"ahora": ahora, "ids": [v.id for v in vencidas]},
        )
    for operador in sorted({v.operador_id for v in vencidas}):
        notificar(sesion, operador, Aviso.REASIGNACION)
    return len(vencidas)


def procesar_temporizadores(sesion: Session, *, ahora: datetime | None = None) -> dict[str, int]:
    """Aplica los temporizadores y reparte la cola en la transacción del llamador."""
    bloquear_reparto(sesion)
    ahora = (ahora if ahora is not None else datetime.now(UTC)).astimezone(UTC)
    _iniciar_plazos_anteriores(sesion)
    vencidas = _devolver_vencidas(sesion, ahora)
    cerradas = cerrar_por_inactividad(sesion, ahora=ahora)
    asignadas = repartir_cola(sesion, ahora=ahora)
    return {"vencidas": vencidas, "cerradas": cerradas, "asignadas": asignadas}


def ejecutar_ciclo() -> None:
    with Session(obtener_motor()) as sesion, sesion.begin():
        resumen = procesar_temporizadores(sesion)
    nivel = logging.INFO if any(resumen.values()) else logging.DEBUG
    registro.log(nivel, "ciclo de temporizadores", extra={"datos": resumen})


async def programar(detener: asyncio.Event) -> None:
    """Ejecuta un ciclo al iniciar y después cada minuto sin solapar ciclos."""
    registro.info("temporizadores iniciados", extra={"datos": {"intervalo_segundos": INTERVALO_SEGUNDOS}})
    reloj = asyncio.get_running_loop()
    while not detener.is_set():
        inicio = reloj.time()
        try:
            await asyncio.to_thread(ejecutar_ciclo)
        except Exception as error:  # noqa: BLE001 - el siguiente ciclo debe seguir disponible
            registro.error(
                "falló un ciclo de temporizadores",
                extra={"datos": {"tipo_error": type(error).__name__}},
            )
        espera = max(0, INTERVALO_SEGUNDOS - (reloj.time() - inicio))
        try:
            await asyncio.wait_for(detener.wait(), timeout=espera)
        except TimeoutError:
            pass
