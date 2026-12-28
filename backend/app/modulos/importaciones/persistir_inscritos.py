"""Persistencia de inscritos y aplicación del contrato de etapas de T-20."""

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from app.modulos.leads.etapas import TransicionInvalida, cambiar_etapa

from .cruce_inscritos import ContactoCruce, CruceInscrito, clave_reimportacion, telefono_registrable
from .inscritos import InscritoLeido, normalizar_ci
from .persistencia import completar_campos_vacios


@dataclass(frozen=True)
class VinculoInscrito:
    cruce: CruceInscrito
    lead_id: int | None = None
    aviso: str | None = None
    preservar_previo: bool = False


def contactos_para_cruce(sesion: Session, inscritos: list[InscritoLeido]) -> list[ContactoCruce]:
    criterios = {
        "cis": list({i.ci for i in inscritos if i.ci}),
        "telefonos": list({i.telefono.e164 for i in inscritos if i.telefono.une_contactos}),
        "fechas": list({i.fecha_nacimiento.valor for i in inscritos if i.fecha_nacimiento.valor}),
    }
    if not any(criterios.values()):
        return []
    filas = sesion.execute(
        text(
            """
            WITH RECURSIVE candidatos AS (
                SELECT id, nombre, ci, telefono_e164, fecha_nacimiento, fusionado_en_id
                FROM crm.contacto
                WHERE ci = ANY(:cis) OR telefono_e164 = ANY(:telefonos) OR fecha_nacimiento = ANY(:fechas)
            ), cadena AS (
                SELECT id AS origen, id, fusionado_en_id FROM candidatos
                UNION
                SELECT cadena.origen, c.id, c.fusionado_en_id
                FROM cadena JOIN crm.contacto c ON c.id = cadena.fusionado_en_id
            )
            SELECT cadena.id, c.nombre, c.ci, c.telefono_e164, c.fecha_nacimiento
            FROM cadena JOIN candidatos c ON c.id = cadena.origen
            WHERE cadena.fusionado_en_id IS NULL
            """
        ),
        criterios,
    ).mappings()
    return [ContactoCruce(**fila) for fila in filas]


def buscar_inscrito(sesion: Session, inscrito: InscritoLeido, periodo_id: int) -> RowMapping | None:
    clave = clave_reimportacion(inscrito, periodo_id)
    parametros = {
        "periodo": periodo_id,
        "ci": inscrito.ci,
        "telefono": telefono_registrable(inscrito) or "",
        "nombre": inscrito.nombre_normalizado,
    }
    criterio = (
        "ci = :ci"
        if clave[1] == "ci"
        else "ci IS NULL AND coalesce(telefono_e164, '') = :telefono AND nombre_normalizado = :nombre"
    )
    exacto = (
        sesion.execute(
            text(f"SELECT * FROM crm.inscrito WHERE periodo_id = :periodo AND {criterio} FOR UPDATE"),
            parametros,
        )
        .mappings()
        .one_or_none()
    )
    if exacto is not None or not inscrito.telefono.une_contactos:
        return exacto
    # El informe puede añadir o quitar el CI entre cargas. Solo el mismo teléfono válido
    # y nombre permite conservar la fila y el CI previo cuando hay una única opción.
    alternativas = (
        sesion.execute(
            text(
                "SELECT * FROM crm.inscrito WHERE periodo_id = :periodo AND telefono_e164 = :telefono "
                "AND nombre_normalizado = :nombre AND (ci IS NULL OR CAST(:ci AS text) IS NULL) "
                "ORDER BY id LIMIT 2 FOR UPDATE"
            ),
            parametros,
        )
        .mappings()
        .all()
    )
    return alternativas[0] if len(alternativas) == 1 else None


def _ci_de_otro_contacto(sesion: Session, ci: str, contacto_id: int) -> bool:
    return bool(
        sesion.scalar(
            text(
                """
            WITH RECURSIVE titular AS (
                SELECT id, fusionado_en_id FROM crm.contacto WHERE ci = :ci
                UNION
                SELECT c.id, c.fusionado_en_id FROM titular JOIN crm.contacto c ON c.id = titular.fusionado_en_id
            )
            SELECT EXISTS (SELECT 1 FROM titular WHERE fusionado_en_id IS NULL AND id <> :contacto)
            """
            ),
            {"ci": ci, "contacto": contacto_id},
        )
    )


def resolver_vinculo(
    sesion: Session,
    inscrito: InscritoLeido,
    propuesta: CruceInscrito,
    previo: RowMapping | None,
    periodo_id: int,
) -> VinculoInscrito:
    confirmado = previo is not None and previo["contacto_id"] is not None
    if confirmado:
        propuesta = CruceInscrito(propuesta.fila, previo["estado_cruce"], previo["metodo_cruce"], previo["contacto_id"])
    if propuesta.contacto_id is None:
        causa = "Hay varias coincidencias exactas." if propuesta.estado == "revision" else None
        return VinculoInscrito(propuesta, aviso=causa)

    contacto = sesion.execute(
        text("SELECT ci, fusionado_en_id FROM crm.contacto WHERE id = :id FOR UPDATE"),
        {"id": propuesta.contacto_id},
    ).one_or_none()
    if contacto is None or contacto.fusionado_en_id is not None:
        if confirmado:
            return VinculoInscrito(
                CruceInscrito(propuesta.fila, "revision", propuesta.metodo),
                aviso="El contacto vinculado fue fusionado. Revisa el vínculo.",
                preservar_previo=True,
            )
        return VinculoInscrito(
            CruceInscrito(propuesta.fila, "revision", propuesta.metodo), aviso="El contacto cambió durante el cruce."
        )

    if inscrito.ci and (
        (contacto.ci and inscrito.ci != normalizar_ci(contacto.ci))
        or _ci_de_otro_contacto(sesion, inscrito.ci, propuesta.contacto_id)
    ):
        return VinculoInscrito(
            CruceInscrito(propuesta.fila, "revision", propuesta.metodo),
            aviso="El CI del informe contradice el vínculo confirmado. Se conserva el vínculo anterior."
            if confirmado
            else "El CI difiere del contacto encontrado.",
            preservar_previo=confirmado,
        )

    lead = sesion.execute(
        text("SELECT id, inscrito_id FROM crm.lead WHERE contacto_id = :id AND periodo_id = :periodo FOR UPDATE"),
        {"id": propuesta.contacto_id, "periodo": periodo_id},
    ).one_or_none()
    if lead is None:
        return VinculoInscrito(propuesta, aviso="El contacto no tiene un lead en el periodo elegido.")
    if lead.inscrito_id is not None and (previo is None or lead.inscrito_id != previo["id"]):
        if confirmado:
            return VinculoInscrito(propuesta, aviso="El lead del periodo está vinculado a otro inscrito.")
        return VinculoInscrito(
            CruceInscrito(propuesta.fila, "revision", propuesta.metodo),
            aviso="El lead ya está vinculado a otra inscripción.",
        )
    return VinculoInscrito(propuesta, lead_id=lead.id)


def guardar_inscrito(
    sesion: Session,
    valores: dict,
    previo: RowMapping | None,
) -> tuple[int, str]:
    if previo is None:
        columnas = ", ".join(valores)
        parametros = ", ".join(f":{columna}" for columna in valores)
        id_inscrito = sesion.execute(
            text(f"INSERT INTO crm.inscrito ({columnas}) VALUES ({parametros}) RETURNING id"),
            valores,
        ).scalar_one()
        return id_inscrito, "nuevo"

    cambios = {campo: valor for campo, valor in valores.items() if previo[campo] != valor}
    if not cambios or cambios.keys() == {"importacion_id"}:
        return previo["id"], "sin_cambios"
    asignaciones = ", ".join(f"{campo} = :{campo}" for campo in cambios)
    sesion.execute(
        text(f"UPDATE crm.inscrito SET {asignaciones} WHERE id = :id"),
        {**cambios, "id": previo["id"]},
    )
    return previo["id"], "actualizado"


def aplicar_vinculo(
    sesion: Session,
    inscrito_id: int,
    inscrito: InscritoLeido,
    cruce: CruceInscrito,
    colegio_id: int | None,
    lead_id: int | None,
    autor: int,
    momento: datetime,
) -> bool:
    if cruce.contacto_id is None:
        return False
    contacto = (
        sesion.execute(
            text(
                "SELECT id, ci, fecha_nacimiento, sexo, unidad_educativa_id, localidad FROM crm.contacto "
                "WHERE id = :id AND fusionado_en_id IS NULL FOR UPDATE"
            ),
            {"id": cruce.contacto_id},
        )
        .mappings()
        .one_or_none()
    )
    if contacto is None:
        return False
    ci = inscrito.ci
    previo = normalizar_ci(contacto["ci"])
    if ci and ((previo and ci != previo) or _ci_de_otro_contacto(sesion, ci, cruce.contacto_id)):
        raise TransicionInvalida("El CI cambió después de resolver el vínculo.")
    if (
        ci
        and not previo
        and sesion.scalar(
            text("SELECT id FROM crm.contacto WHERE ci = :ci AND id <> :id"), {"ci": ci, "id": cruce.contacto_id}
        )
        is not None
    ):
        ci = None
    nacimiento = inscrito.fecha_nacimiento.valor
    completar_campos_vacios(
        sesion,
        "crm.contacto",
        contacto,
        {
            "ci": ci,
            "fecha_nacimiento": nacimiento if nacimiento and nacimiento > date(1920, 1, 1) else None,
            "sexo": inscrito.sexo,
            "unidad_educativa_id": colegio_id,
            "localidad": inscrito.localidad,
        },
    )
    return lead_id is not None and cambiar_etapa(
        sesion,
        lead_id,
        "inscrito",
        "sistema",
        inscrito_id=inscrito_id,
        usuario_id=autor,
        ahora=momento,
    )
