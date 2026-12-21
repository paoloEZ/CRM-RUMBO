"""Horario de atención y plazos en minutos hábiles (RN-05, RN-09)."""

from bisect import bisect_left
from datetime import UTC, date, datetime, time, timedelta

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


def _franjas(sesion: Session) -> dict[int, list[tuple[timedelta, timedelta]]]:
    franjas: dict[int, list[tuple[timedelta, timedelta]]] = {}
    for dia, segundo_inicio, segundo_fin in sesion.execute(
        text(
            "SELECT dia_semana, extract(epoch FROM hora_inicio), extract(epoch FROM hora_fin) "
            "FROM horario_atencion ORDER BY dia_semana, hora_inicio"
        )
    ):
        # PostgreSQL permite 24:00 como límite, fuera del rango de datetime.time.
        inicio = timedelta(seconds=float(segundo_inicio))
        fin = timedelta(seconds=float(segundo_fin))
        del_dia = franjas.setdefault(dia, [])
        if del_dia and inicio <= del_dia[-1][1]:
            previo, hasta = del_dia[-1]
            del_dia[-1] = (previo, max(hasta, fin))
        else:
            del_dia.append((inicio, fin))
    return franjas


def vencimiento_en_horario(sesion: Session, desde: datetime, minutos: int) -> datetime | None:
    """Suma minutos al calendario local omitiendo cierres y feriados."""
    franjas = _franjas(sesion)
    if not franjas:
        return None

    zona = obtener_config().zona
    local = desde.astimezone(zona).replace(tzinfo=None)
    fecha = local.date()
    feriados = (
        sesion.execute(text("SELECT fecha FROM feriado WHERE fecha >= :desde ORDER BY fecha"), {"desde": fecha})
        .scalars()
        .all()
    )
    semana = sum(
        (fin - inicio for del_dia in franjas.values() for inicio, fin in del_dia),
        timedelta(),
    )
    restante = timedelta(minutes=minutos)
    un_dia = timedelta(days=1)
    while True:
        indice = bisect_left(feriados, fecha)
        proximo = feriados[indice] if indice < len(feriados) else None
        if proximo != fecha:
            # Saltar semanas enteras sin feriados evita recorrer años si el plazo es grande.
            if fecha > local.date():
                semanas = min(
                    ((proximo or date.max) - fecha).days // 7,
                    (restante - datetime.resolution) // semana,
                )
                if semanas > 0:
                    fecha += timedelta(weeks=semanas)
                    restante -= semanas * semana
                    continue

            medianoche = datetime.combine(fecha, time.min)
            transcurrido = max(timedelta(), local - medianoche)
            for inicio, fin in franjas.get(fecha.isoweekday(), ()):
                comienzo = max(transcurrido, inicio)
                duracion = fin - comienzo
                if duracion <= timedelta():
                    continue
                if restante <= duracion:
                    try:
                        return (medianoche + comienzo + restante).replace(tzinfo=zona).astimezone(UTC)
                    except OverflowError:
                        return None
                restante -= duracion

        if fecha == date.max:
            return None
        fecha += un_dia
