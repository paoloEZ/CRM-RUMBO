"""Prepara el cruce y el informe de T-26 tras importar las dos bases ficticias."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.nucleo.bd import cerrar_motor, obtener_motor
from app.nucleo.config import obtener_config

PERIODO = "1/2027"
ZONA = ZoneInfo("America/La_Paz")


@dataclass(frozen=True)
class Prospecto:
    telefono: str
    nombre: str
    nacimiento: date | None = None
    operador: str | None = None
    sede: str | None = None


_PROSPECTOS = (
    Prospecto("+59170002601", "Alba Ficticia T26", operador="funcionario1@rumbo.test", sede="Cochabamba"),
    Prospecto("+59170002602", "Bruno Ficticio T26", date(2001, 12, 15), "funcionario1@rumbo.test", "Cochabamba"),
    Prospecto("+59170002603", "Dani Homónimo T26", date(2002, 7, 2)),
    Prospecto("+5568900002626", "Clara Ficticia T26", operador="funcionario2@rumbo.test", sede="Ivirgarzama"),
    Prospecto("+5568900002627", "Dani Homónimo T26", date(2002, 7, 2)),
)


def preparar(sesion: Session, hoy: date) -> date:
    """Completa solo datos vacíos de los prospectos ficticios, en la transacción del llamador."""
    anterior = hoy - timedelta(days=1)
    jornadas = set()
    for prospecto in _PROSPECTOS:
        contacto = sesion.execute(
            text(
                "SELECT id, fecha_nacimiento FROM crm.contacto "
                "WHERE telefono_e164 = :telefono AND nombre = :nombre AND fusionado_en_id IS NULL FOR UPDATE"
            ),
            {"telefono": prospecto.telefono, "nombre": prospecto.nombre},
        ).one_or_none()
        if contacto is None:
            raise ValueError("Primero confirma ambas bases ficticias en Importaciones.")
        if prospecto.nacimiento is not None:
            if contacto.fecha_nacimiento not in (None, prospecto.nacimiento):
                raise ValueError("Una fecha existente difiere de los datos ficticios de T-26.")
            sesion.execute(
                text(
                    "UPDATE crm.contacto SET fecha_nacimiento = :nacimiento "
                    "WHERE id = :contacto AND fecha_nacimiento IS NULL"
                ),
                {"contacto": contacto.id, "nacimiento": prospecto.nacimiento},
            )
        if prospecto.operador is not None:
            responsable = sesion.execute(
                text(
                    "UPDATE crm.lead AS l SET operador_ultimo_id = u.id FROM crm.usuario u, crm.periodo p, crm.sede s "
                    "WHERE l.contacto_id = :contacto AND l.canal_origen = 'importacion' "
                    "AND l.periodo_id = p.id AND p.codigo = :periodo AND l.sede_id = s.id AND s.nombre = :sede "
                    "AND u.email = :operador AND u.activo AND u.rol = 'operador' "
                    "AND (l.operador_ultimo_id IS NULL OR l.operador_ultimo_id = u.id) "
                    "RETURNING u.id, l.sede_id"
                ),
                {"contacto": contacto.id, "periodo": PERIODO, "sede": prospecto.sede, "operador": prospecto.operador},
            ).one_or_none()
            if responsable is None:
                raise ValueError("Revisa el período, las sedes de los leads y los operadores ficticios.")
            jornadas.add(tuple(responsable))

    sesion.execute(
        text(
            "INSERT INTO crm.jornada (usuario_id, sede_id, fecha, comentarios_recibidos, otros_recibidos, "
            "observaciones) "
            "VALUES (:operador, :sede, :fecha, 4, 1, 'Jornada ficticia T26') ON CONFLICT DO NOTHING"
        ),
        [{"operador": operador, "sede": sede, "fecha": anterior} for operador, sede in sorted(jornadas)],
    )
    return anterior


def main() -> None:
    if obtener_config().entorno != "pruebas":
        raise SystemExit("Ejecuta T-26 en el proyecto Docker aislado con ENTORNO=pruebas.")
    hoy = datetime.now(ZONA).date()
    try:
        with Session(obtener_motor()) as sesion, sesion.begin():
            anterior = preparar(sesion, hoy)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    finally:
        cerrar_motor()
    print(f"Datos ficticios preparados. Consulta el informe del {anterior:%d/%m/%Y} al {hoy:%d/%m/%Y}.")


if __name__ == "__main__":
    main()
