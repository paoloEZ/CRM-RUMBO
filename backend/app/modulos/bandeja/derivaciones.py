"""Derivación a Plataforma desde P02 (HU-27, RN-51)."""

import json
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modulos.bandeja.avisos import Aviso, notificar_conversacion, notificar_visibilidad
from app.modulos.bandeja.consulta import Id, Sesion, UsuarioBandeja
from app.modulos.bandeja.horario import vencimiento_en_horario
from app.modulos.bandeja.permisos import FICHA_EDITABLE, acceso
from app.modulos.leads.etapas import FECHA_BOLIVIA, PERIODO_EN_FECHA, TransicionInvalida, cambiar_etapa

router = APIRouter(prefix="/bandeja/conversaciones/{conversacion_id}/derivaciones", tags=["bandeja"])
Tipo = Literal["inscripcion", "documentacion", "factura", "pago_exterior"]
Campo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Detalle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Telefono = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+[1-9][0-9]{7,14}$")]

TITULOS = {
    "inscripcion": "Inscripción",
    "documentacion": "Documentación",
    "factura": "Factura",
    "pago_exterior": "Pago desde el exterior",
}
CAMPOS = {
    "inscripcion": ("nombre", "telefono", "carrera", "sede", "periodo"),
    "documentacion": ("nombre", "telefono", "ci", "documento"),
    "factura": ("nombre", "ci", "numero_factura", "correccion"),
    "pago_exterior": ("nombre", "telefono", "pais_residencia", "carrera", "sede"),
}
ETIQUETAS = {
    "nombre": "Nombre completo",
    "telefono": "Teléfono",
    "carrera": "Carrera",
    "sede": "Sede",
    "periodo": "Periodo",
    "tutor": "Nombre del tutor",
    "parentesco": "Parentesco del tutor",
    "ci": "CI",
    "documento": "Detalle del documento",
    "numero_factura": "Número de factura",
    "correccion": "Corrección pedida",
    "pais_residencia": "País de residencia",
}
PARENTESCOS = {"padre": "Padre", "madre": "Madre", "tutor_legal": "Tutor legal", "otro": "Otro"}
_COLUMNAS = "id, tipo, datos, estado, enviada_en, vence_en"
_NO_DISPONIBLE = "La derivación no está disponible para esta conversación."


class SolicitudDerivacion(BaseModel):
    tipo: Tipo
    telefono: Telefono | None = None
    ci: Campo | None = None
    documento: Detalle | None = None
    numero_factura: Campo | None = None
    correccion: Detalle | None = None
    pais_residencia: Campo | None = None


class Derivacion(BaseModel):
    id: int
    tipo: Tipo
    texto: str
    estado: str
    enviada_en: datetime | None
    vence_en: datetime | None


def _bloquear(sesion: Session, sql: str, parametros: dict) -> RowMapping | None:
    try:
        return sesion.execute(text(sql), parametros).mappings().one_or_none()
    except OperationalError as falla:
        if getattr(falla.orig, "sqlstate", None) != "55P03":
            raise
        raise HTTPException(409, "La conversación o la ficha está en uso. Inténtalo de nuevo.") from None


def _contacto(sesion: Session, id: int, usuario: UsuarioBandeja) -> RowMapping:
    fila = _bloquear(
        sesion,
        f"""
        SELECT ct.id, ct.nombre, ct.telefono_e164, ct.ci, ct.tutor_parentesco, tutor.nombre AS tutor,
               fn_edad_actual(ct.fecha_nacimiento, ct.edad_declarada, ct.edad_declarada_en) AS edad
        FROM conversacion cv JOIN contacto ct ON ct.id = cv.contacto_id
        LEFT JOIN contacto tutor ON tutor.id = ct.tutor_contacto_id
        WHERE cv.id = :id AND ct.fusionado_en_id IS NULL AND ({FICHA_EDITABLE})
        FOR NO KEY UPDATE OF cv, ct NOWAIT
        """,
        {**acceso(usuario), "id": id},
    )
    if fila is None:
        raise HTTPException(404, _NO_DISPONIBLE)
    return fila


def _lead(sesion: Session, contacto_id: int) -> RowMapping | None:
    return _bloquear(
        sesion,
        f"""
        SELECT ld.id, p.codigo AS periodo, s.nombre AS sede, c.nombre AS carrera
        FROM ({PERIODO_EN_FECHA.format(fecha=FECHA_BOLIVIA)}) p
        JOIN lead ld ON ld.periodo_id = p.id AND ld.contacto_id = :contacto
        LEFT JOIN sede s ON s.id = ld.sede_id LEFT JOIN carrera c ON c.id = ld.carrera_id
        FOR NO KEY UPDATE OF ld NOWAIT
        """,
        {"contacto": contacto_id},
    )


def _datos(solicitud: SolicitudDerivacion, contacto: RowMapping, lead: RowMapping | None) -> dict[str, str]:
    datos = solicitud.model_dump(exclude={"tipo"})
    datos.update(nombre=contacto["nombre"], telefono=contacto["telefono_e164"] or solicitud.telefono)
    datos["ci"] = contacto["ci"] or solicitud.ci
    if lead is not None:
        datos.update(carrera=lead["carrera"], sede=lead["sede"], periodo=lead["periodo"])
    campos = CAMPOS[solicitud.tipo]
    if solicitud.tipo == "inscripcion" and contacto["edad"] is not None and contacto["edad"] < 18:
        datos.update(tutor=contacto["tutor"], parentesco=PARENTESCOS.get(contacto["tutor_parentesco"]))
        campos += ("tutor", "parentesco")
    copia = {campo: " ".join((datos.get(campo) or "").split()) for campo in campos}
    faltan = [ETIQUETAS[campo] for campo, valor in copia.items() if not valor]
    if faltan:
        raise HTTPException(422, "Completa los datos para derivar: " + ", ".join(faltan) + ".")
    return copia


def _respuesta(fila: RowMapping) -> Derivacion:
    tipo = fila["tipo"]
    datos = fila["datos"]
    campos = CAMPOS[tipo] + ("tutor", "parentesco")
    lineas = [f"Derivación a Plataforma · {TITULOS[tipo]}"]
    lineas.extend(f"{ETIQUETAS[campo]}: {datos[campo]}" for campo in campos if campo in datos)
    return Derivacion.model_validate(dict(fila, texto="\n".join(lineas)))


@router.get("")
def listar_pendientes(
    conversacion_id: Id, usuario: UsuarioBandeja, sesion: Sesion, respuesta: Response
) -> list[Derivacion]:
    respuesta.headers["Cache-Control"] = "no-store"
    filas = (
        sesion.execute(
            text(
                f"""
                SELECT d.id, d.tipo, d.datos, d.estado, d.enviada_en, d.vence_en
                FROM conversacion cv JOIN contacto ct ON ct.id = cv.contacto_id
                LEFT JOIN derivacion d ON d.conversacion_id = cv.id
                    AND d.unidad = 'plataforma' AND d.estado = 'pendiente_envio'
                WHERE cv.id = :id AND ct.fusionado_en_id IS NULL AND ({FICHA_EDITABLE})
                ORDER BY d.id DESC
                """
            ),
            {**acceso(usuario), "id": conversacion_id},
        )
        .mappings()
        .all()
    )
    if not filas:
        raise HTTPException(404, _NO_DISPONIBLE)
    return [_respuesta(fila) for fila in filas if fila["id"] is not None]


@router.post("", status_code=201)
def crear_derivacion(
    conversacion_id: Id, solicitud: SolicitudDerivacion, usuario: UsuarioBandeja, sesion: Sesion, respuesta: Response
) -> Derivacion:
    respuesta.headers["Cache-Control"] = "no-store"
    contacto = _contacto(sesion, conversacion_id, usuario)
    lead = _lead(sesion, contacto["id"])
    datos = _datos(solicitud, contacto, lead)
    anterior = (
        sesion.execute(
            text(
                f"SELECT {_COLUMNAS} FROM derivacion WHERE conversacion_id = :id AND unidad = 'plataforma' "
                "AND tipo = :tipo AND estado = 'pendiente_envio' ORDER BY id DESC LIMIT 1"
            ),
            {"id": conversacion_id, "tipo": solicitud.tipo},
        )
        .mappings()
        .one_or_none()
    )
    if anterior is not None:
        if anterior["datos"] != datos:
            raise HTTPException(409, "Ya hay una derivación de ese tipo pendiente de envío. Abre el aviso guardado.")
        return _respuesta(anterior)

    ahora = datetime.now(UTC)
    if solicitud.tipo == "inscripcion":
        assert lead is not None  # El periodo, la sede y la carrera se validaron para el lead vigente.
        try:
            cambio = cambiar_etapa(sesion, lead["id"], "derivado", "sistema", usuario_id=usuario.id, ahora=ahora)
        except TransicionInvalida as falla:
            raise HTTPException(422, str(falla)) from None
        if cambio:
            notificar_conversacion(sesion, conversacion_id, Aviso.CHAT)
            notificar_visibilidad(sesion, None, cola=False)
    fila = (
        sesion.execute(
            text(
                f"""
            INSERT INTO derivacion (conversacion_id, contacto_id, lead_id, tipo, datos, creada_por, creada_en)
            VALUES (:conversacion, :contacto, :lead, :tipo, CAST(:datos AS jsonb), :usuario, :ahora)
            RETURNING {_COLUMNAS}
            """
            ),
            {
                "conversacion": conversacion_id,
                "contacto": contacto["id"],
                "lead": lead["id"] if lead else None,
                "tipo": solicitud.tipo,
                "datos": json.dumps(datos),
                "usuario": usuario.id,
                "ahora": ahora,
            },
        )
        .mappings()
        .one()
    )
    sesion.commit()
    return _respuesta(fila)


@router.delete("/{derivacion_id}", status_code=204)
def descartar_pendiente(conversacion_id: Id, derivacion_id: Id, usuario: UsuarioBandeja, sesion: Sesion) -> None:
    _contacto(sesion, conversacion_id, usuario)
    descartada = sesion.scalar(
        text(
            """
            UPDATE derivacion SET estado = 'cancelada'
            WHERE id = :id AND conversacion_id = :conversacion AND unidad = 'plataforma'
              AND estado IN ('pendiente_envio', 'cancelada') AND enviada_en IS NULL
            RETURNING id
            """
        ),
        {"id": derivacion_id, "conversacion": conversacion_id},
    )
    if descartada is None:
        raise HTTPException(404, "No hay un aviso pendiente con ese identificador.")
    sesion.commit()


@router.post("/{derivacion_id}/confirmar-envio")
def confirmar_envio(
    conversacion_id: Id, derivacion_id: Id, usuario: UsuarioBandeja, sesion: Sesion, respuesta: Response
) -> Derivacion:
    respuesta.headers["Cache-Control"] = "no-store"
    _contacto(sesion, conversacion_id, usuario)
    claves = {"id": derivacion_id, "conversacion": conversacion_id}
    filtro = "id = :id AND conversacion_id = :conversacion AND unidad = 'plataforma'"
    fila = _bloquear(sesion, f"SELECT {_COLUMNAS} FROM derivacion WHERE {filtro} FOR NO KEY UPDATE NOWAIT", claves)
    if fila is None:
        raise HTTPException(404, "La derivación no pertenece a esta conversación.")
    if fila["estado"] == "enviada":
        return _respuesta(fila)
    if fila["estado"] != "pendiente_envio":
        raise HTTPException(409, "La derivación ya no está pendiente de envío.")

    ahora = datetime.now(UTC)
    horas = sesion.scalar(text("SELECT valor FROM parametro WHERE clave = 'derivacion.plazo_horas_habiles'"))
    vence = vencimiento_en_horario(sesion, ahora, horas * 60)
    if vence is None:
        raise HTTPException(422, "Configura el horario de atención para registrar el envío.")
    enviada = (
        sesion.execute(
            text(
                f"UPDATE derivacion SET estado = 'enviada', enviada_en = :ahora, vence_en = :vence "
                f"WHERE {filtro} RETURNING {_COLUMNAS}"
            ),
            {**claves, "ahora": ahora, "vence": vence},
        )
        .mappings()
        .one()
    )
    sesion.commit()
    return _respuesta(enviada)
