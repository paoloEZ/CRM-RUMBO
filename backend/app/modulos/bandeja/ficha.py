"""Edición de la ficha desde una conversación P02 (T-20)."""

from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modulos.bandeja.avisos import Aviso, notificar, notificar_visibilidad
from app.modulos.bandeja.consulta import LEAD_VIGENTE, REVISION_FICHA, Id, Sesion, UsuarioBandeja
from app.modulos.bandeja.permisos import FICHA_EDITABLE, SEDE_CONVERSACION, acceso
from app.modulos.leads.etapas import EtapaManual, TransicionInvalida, cambiar_etapa, registrar_historial
from app.nucleo.config import obtener_config
from app.nucleo.telefonos import normalizar_telefono
from app.nucleo.texto import normalizar_texto

router = APIRouter(prefix="/bandeja", tags=["bandeja"])
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Identificador = Annotated[int, Field(gt=0, le=2**31 - 1)]
TIPO = Literal["sin_clasificar", "prospecto", "estudiante", "tutor", "otro"]
CONTACTO = {
    "nombre",
    "tipo",
    "sexo",
    "fecha_nacimiento",
    "edad_declarada",
    "nivel_academico",
    "departamento_id",
    "localidad",
}
INTERES = {"sede_id", "carrera_id", "carreras_adicionales"}
_CONFLICTO = "La ficha cambió mientras la editabas. Vuelve a abrirla para ver los datos actualizados."


class Tutor(BaseModel):
    nombre: Texto
    parentesco: Literal["padre", "madre", "tutor_legal", "otro"]
    telefono: Annotated[str, StringConstraints(strip_whitespace=True, max_length=32)] | None = None


class CambiosFicha(BaseModel):
    revision: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    nombre: Texto | None = None
    tipo: TIPO = "sin_clasificar"
    sexo: Literal["femenino", "masculino", "prefiere_no_decir"] | None = None
    fecha_nacimiento: date | None = None
    edad_declarada: Annotated[int, Field(ge=10, le=99)] | None = None
    nivel_academico: Literal["colegio", "bachiller", "universitario", "profesional", "otro"] | None = None
    departamento_id: Identificador | None = None
    localidad: Texto | None = None
    tutor: Tutor | None = None
    sede_id: Identificador | None = None
    carrera_id: Identificador | None = None
    carreras_adicionales: list[Identificador] = Field(default_factory=list, max_length=100)
    etapa: EtapaManual | None = None
    motivo_id: Identificador | None = None
    motivo_detalle: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    intencion_inscripcion: bool = False


class Opcion(BaseModel):
    id: int
    nombre: str


class CatalogosFicha(BaseModel):
    sedes: list[Opcion]
    carreras: list[Opcion]
    departamentos: list[Opcion]
    motivos_perdida: list[Opcion]


@router.get("/catalogos-ficha")
def catalogos_ficha(_: UsuarioBandeja, sesion: Sesion, respuesta: Response) -> CatalogosFicha:
    respuesta.headers["Cache-Control"] = "no-store"
    catalogos = {
        "sedes": ("sede", "WHERE activa"),
        "carreras": ("carrera", "WHERE activa"),
        "departamentos": ("departamento", ""),
        "motivos_perdida": ("motivo_perdida", "WHERE activo"),
    }
    return CatalogosFicha.model_validate(
        {
            clave: sesion.execute(text(f"SELECT id, nombre FROM {tabla} {filtro} ORDER BY nombre, id")).mappings().all()
            for clave, (tabla, filtro) in catalogos.items()
        }
    )


def _bloquear_ficha(sesion: Session, id: int, usuario: UsuarioBandeja) -> RowMapping:
    fila = (
        sesion.execute(
            text(
                f"""
            SELECT ct.id AS contacto_id, ct.tipo, ct.tutor_contacto_id, cv.operador_id, cv.estado, cv.linea_id,
                   vigente.id AS lead_id, vigente.etapa, vigente.xmin::text AS version_lead,
                   periodo_actual.id AS periodo_id,
                   vigente.sede_id, vigente.carrera_id, {REVISION_FICHA} AS revision,
                   {SEDE_CONVERSACION} AS sede_anterior
            FROM conversacion cv JOIN contacto ct ON ct.id = cv.contacto_id
            JOIN linea l ON l.id = cv.linea_id LEFT JOIN lead ld ON ld.id = cv.lead_id
            {LEAD_VIGENTE}
            WHERE cv.id = :id AND ct.fusionado_en_id IS NULL AND ({FICHA_EDITABLE})
            FOR NO KEY UPDATE OF cv, ct NOWAIT
            """
            ),
            {**acceso(usuario), "id": id},
        )
        .mappings()
        .one_or_none()
    )
    if fila is None:
        raise HTTPException(404, "La ficha no está disponible para edición en esta conversación.")
    if fila["lead_id"] is not None:
        version = sesion.scalar(
            text("SELECT xmin::text FROM lead WHERE id = :id FOR NO KEY UPDATE NOWAIT"), {"id": fila["lead_id"]}
        )
        if version != fila["version_lead"]:
            raise HTTPException(409, _CONFLICTO)
    return fila


def _validar_catalogo(sesion: Session, tabla: str, ids: list[int], condicion: str, mensaje: str) -> None:
    if ids:
        total = sesion.scalar(text(f"SELECT count(*) FROM {tabla} WHERE id = ANY(:ids) {condicion}"), {"ids": ids})
        if total != len(set(ids)):
            raise HTTPException(422, mensaje)


def _actualizar(sesion: Session, tabla: str, id: int, cambios: dict) -> None:
    if cambios:
        columnas = ", ".join(f"{campo} = :{campo}" for campo in cambios)
        sesion.execute(text(f"UPDATE {tabla} SET {columnas} WHERE id = :id"), {**cambios, "id": id})


def _buscar_tutor(sesion: Session, datos: Tutor, actual: int | None) -> int:
    telefono = None
    if datos.telefono:
        normalizado = normalizar_telefono(datos.telefono)
        if not normalizado.une_contactos:
            raise HTTPException(422, "Registra un celular válido para el tutor o deja el campo vacío.")
        telefono = normalizado.e164
    if telefono is None and actual is not None:
        previo = sesion.execute(
            text("SELECT nombre, telefono_e164 FROM contacto WHERE id = :id AND tipo = 'tutor'"),
            {"id": actual},
        ).one_or_none()
        if (
            previo
            and previo.telefono_e164 is None
            and normalizar_texto(previo.nombre) == normalizar_texto(datos.nombre)
        ):
            return actual
    creado = sesion.scalar(
        text(
            """
            INSERT INTO contacto (nombre, telefono_e164, tipo) VALUES (:nombre, :telefono, 'tutor')
            ON CONFLICT (telefono_e164) DO NOTHING RETURNING id
            """
        ),
        {"nombre": datos.nombre, "telefono": telefono},
    )
    if creado is not None:
        return creado
    coincidencia = sesion.execute(
        text(
            "SELECT id, nombre FROM contacto WHERE telefono_e164 = :telefono "
            "AND tipo = 'tutor' AND fusionado_en_id IS NULL"
        ),
        {"telefono": telefono},
    ).one_or_none()
    if coincidencia is None or normalizar_texto(coincidencia.nombre) != normalizar_texto(datos.nombre):
        raise HTTPException(409, "El celular coincide con otro contacto. Revisa el nombre o el número del tutor.")
    return coincidencia.id


def _guardar_contacto(sesion: Session, actual: RowMapping, datos: CambiosFicha, hoy: date) -> None:
    cambios = datos.model_dump(include=CONTACTO, exclude_unset=True)
    if "edad_declarada" in cambios:
        cambios["edad_declarada_en"] = hoy if datos.edad_declarada is not None else None
    if datos.fecha_nacimiento is not None and not date(1920, 1, 1) < datos.fecha_nacimiento <= hoy:
        raise HTTPException(422, "Ingresa una fecha de nacimiento válida.")
    if datos.departamento_id is not None:
        _validar_catalogo(
            sesion, "departamento", [datos.departamento_id], "", "Selecciona un departamento del catálogo."
        )
    id = actual["contacto_id"]
    _actualizar(sesion, "contacto", id, cambios)
    if "tutor" not in datos.model_fields_set:
        return
    tutor_id = None
    if datos.tutor is not None:
        edad = sesion.scalar(
            text(
                "SELECT fn_edad_actual(fecha_nacimiento, edad_declarada, edad_declarada_en) "
                "FROM contacto WHERE id = :id"
            ),
            {"id": id},
        )
        if edad is None or edad >= 18:
            raise HTTPException(422, "Registra primero la edad del menor para vincular a su tutor.")
        tutor_id = _buscar_tutor(sesion, datos.tutor, actual["tutor_contacto_id"])
    _actualizar(
        sesion,
        "contacto",
        id,
        {
            "tutor_contacto_id": tutor_id,
            "tutor_parentesco": datos.tutor.parentesco if datos.tutor else None,
        },
    )


def _crear_lead(sesion: Session, actual: RowMapping, usuario_id: int, ahora: datetime) -> int:
    lead_id = sesion.scalar(
        text(
            """
            WITH primera AS (
                SELECT cv.linea_id, cv.referral_anuncio_id
                FROM conversacion cv JOIN periodo p ON p.id = :periodo
                WHERE cv.contacto_id = :contacto AND (cv.abierta_en AT TIME ZONE 'America/La_Paz')::date
                    BETWEEN p.captacion_desde AND p.captacion_hasta
                ORDER BY cv.abierta_en, cv.id LIMIT 1
            )
            INSERT INTO lead (contacto_id, periodo_id, canal_origen, linea_origen_id, campania_origen_id,
                              operador_ultimo_id, etapa_cambiada_en, creado_en)
            SELECT :contacto, :periodo, l.canal, l.id, a.campania_id, :operador, :ahora, :ahora
            FROM linea l LEFT JOIN primera p ON true
            LEFT JOIN campania_anuncio a ON a.anuncio_externo_id = p.referral_anuncio_id
                AND a.plataforma = CASE WHEN l.canal = 'tiktok' THEN 'tiktok' ELSE 'meta' END
            WHERE l.id = coalesce(p.linea_id, :linea)
            ON CONFLICT (contacto_id, periodo_id) DO NOTHING RETURNING id
            """
        ),
        {
            "contacto": actual["contacto_id"],
            "periodo": actual["periodo_id"],
            "linea": actual["linea_id"],
            "operador": actual["operador_id"],
            "ahora": ahora,
        },
    )
    if lead_id is None:
        raise HTTPException(409, _CONFLICTO)
    registrar_historial(sesion, lead_id, None, "nuevo", "manual", ahora, usuario_id)
    return lead_id


def _guardar_intereses(sesion: Session, lead_id: int, principal: int | None, carreras: list[int] | None) -> None:
    if carreras is not None:
        elegidas = sorted(set(carreras) - {principal})
        previas = set(sesion.scalars(text("SELECT carrera_id FROM lead_interes WHERE lead_id = :id"), {"id": lead_id}))
        agregar = sorted(set(elegidas) - previas)
        _validar_catalogo(sesion, "carrera", agregar, "AND activa", "Selecciona carreras activas del catálogo.")
        sesion.execute(
            text("DELETE FROM lead_interes WHERE lead_id = :id AND NOT (carrera_id = ANY(:carreras))"),
            {"id": lead_id, "carreras": elegidas},
        )
        if agregar:
            sesion.execute(
                text("INSERT INTO lead_interes (lead_id, carrera_id) SELECT :id, unnest(CAST(:carreras AS integer[]))"),
                {"id": lead_id, "carreras": agregar},
            )
    elif principal is not None:
        sesion.execute(
            text("DELETE FROM lead_interes WHERE lead_id = :id AND carrera_id = :carrera"),
            {"id": lead_id, "carrera": principal},
        )


def _guardar_lead(
    sesion: Session, id: int, actual: RowMapping, datos: CambiosFicha, usuario_id: int, ahora: datetime
) -> None:
    requiere_lead = bool(INTERES & datos.model_fields_set or datos.etapa or datos.intencion_inscripcion)
    tipo = datos.tipo if "tipo" in datos.model_fields_set else actual["tipo"]
    if tipo != "prospecto" or actual["periodo_id"] is None:
        if requiere_lead:
            raise HTTPException(
                422, "La ficha del lead requiere un contacto prospecto y un periodo de captación vigente."
            )
        return
    lead_id = actual["lead_id"]
    if lead_id is None:
        lead_id = _crear_lead(sesion, actual, usuario_id, ahora)
    if actual["etapa"] == "inscrito":
        if requiere_lead:
            raise HTTPException(409, "El lead ya tiene una inscripción verificada.")
    else:
        cambios = datos.model_dump(include={"sede_id", "carrera_id"}, exclude_unset=True)
        sede = cambios.get("sede_id", actual["sede_id"])
        carrera = cambios.get("carrera_id", actual["carrera_id"])
        if sede is not None and sede != actual["sede_id"]:
            _validar_catalogo(sesion, "sede", [sede], "AND activa", "Selecciona una sede activa del catálogo.")
        if carrera is not None and carrera != actual["carrera_id"]:
            _validar_catalogo(sesion, "carrera", [carrera], "AND activa", "Selecciona una carrera activa del catálogo.")
        if actual["etapa"] in ("calificado", "informado", "derivado") and (sede is None or carrera is None):
            raise HTTPException(422, "En esta etapa la sede y la carrera deben quedar registradas.")
        if actual["operador_id"] is not None:
            cambios["operador_ultimo_id"] = actual["operador_id"]
        if datos.intencion_inscripcion and not sesion.scalar(
            text("SELECT 1 FROM lead WHERE contacto_id = :id AND intencion_inscripcion_en IS NOT NULL LIMIT 1"),
            {"id": actual["contacto_id"]},
        ):
            cambios["intencion_inscripcion_en"] = ahora
        if "carreras_adicionales" in datos.model_fields_set:
            cambios.update(carrera_id=carrera)
        _actualizar(sesion, "lead", lead_id, cambios)
        _guardar_intereses(
            sesion,
            lead_id,
            carrera,
            datos.carreras_adicionales if "carreras_adicionales" in datos.model_fields_set else None,
        )
        if actual["etapa"] in (None, "nuevo") and sede is not None and carrera is not None:
            cambiar_etapa(sesion, lead_id, "calificado", "sistema", ahora=ahora)
        if datos.etapa:
            if datos.etapa == "perdido" and datos.motivo_id is not None:
                _validar_catalogo(
                    sesion,
                    "motivo_perdida",
                    [datos.motivo_id],
                    "AND activo",
                    "Selecciona un motivo de pérdida vigente.",
                )
            cambiar_etapa(
                sesion,
                lead_id,
                datos.etapa,
                "manual",
                usuario_id=usuario_id,
                motivo_id=datos.motivo_id,
                detalle=datos.motivo_detalle,
                ahora=ahora,
            )
    sesion.execute(
        text("UPDATE conversacion SET lead_id = :lead WHERE id = :id AND lead_id IS DISTINCT FROM :lead"),
        {"id": id, "lead": lead_id},
    )


@router.patch("/conversaciones/{conversacion_id}/ficha", status_code=204)
def guardar_ficha(conversacion_id: Id, datos: CambiosFicha, usuario: UsuarioBandeja, sesion: Sesion) -> None:
    try:
        actual = _bloquear_ficha(sesion, conversacion_id, usuario)
        if actual["revision"] != datos.revision:
            raise HTTPException(409, _CONFLICTO)
        ahora = datetime.now(UTC)
        _guardar_contacto(sesion, actual, datos, ahora.astimezone(obtener_config().zona).date())
        _guardar_lead(sesion, conversacion_id, actual, datos, usuario.id, ahora)
        operadores = sesion.scalars(
            text(
                """
                SELECT DISTINCT operador_id FROM conversacion
                WHERE contacto_id = :contacto AND estado <> 'cerrada' AND operador_id IS NOT NULL
                """
            ),
            {"contacto": actual["contacto_id"]},
        ).all()
        for operador in operadores:
            notificar(sesion, operador, Aviso.CHAT)
        if actual["estado"] == "en_cola":
            notificar_visibilidad(sesion, actual["sede_anterior"], cola=True)
            sede = sesion.scalar(
                text(
                    f"""
                    SELECT {SEDE_CONVERSACION} FROM conversacion cv JOIN linea l ON l.id = cv.linea_id
                    LEFT JOIN lead ld ON ld.id = cv.lead_id WHERE cv.id = :id
                    """
                ),
                {"id": conversacion_id},
            )
            if sede != actual["sede_anterior"]:
                notificar_visibilidad(sesion, sede, cola=True)
        else:
            notificar_visibilidad(sesion, None, cola=False)
        sesion.commit()
    except TransicionInvalida as fallo:
        raise HTTPException(409, str(fallo)) from None
    except OperationalError as fallo:
        if getattr(fallo.orig, "sqlstate", None) not in ("55P03", "40P01"):
            raise
        raise HTTPException(409, "La ficha está en uso. Intenta de nuevo en unos momentos.") from None
