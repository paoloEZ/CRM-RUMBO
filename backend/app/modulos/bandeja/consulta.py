"""Lectura de la bandeja, el chat y el historial autorizado de un contacto."""

from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modulos.bandeja.permisos import (
    AJENA_VISIBLE,
    COLA_VISIBLE,
    DATOS_ACCIONES,
    FICHA_EDITABLE,
    PROPIA_ACTIVA,
    AccionesDisponibles,
    acceso,
    acciones_disponibles,
)
from app.modulos.leads.etapas import FECHA_BOLIVIA, MANUALES, PERIODO_EN_FECHA
from app.nucleo.autenticacion import UsuarioActual, requiere_rol
from app.nucleo.bd import obtener_sesion

router = APIRouter(prefix="/bandeja", tags=["bandeja"])
UsuarioBandeja = Annotated[UsuarioActual, Depends(requiere_rol("operador", "administradora"))]
Sesion = Annotated[Session, Depends(obtener_sesion)]
Id = Annotated[int, Path(gt=0, le=2**63 - 1)]
Estado = Literal["asignada", "en_atencion", "esperando_prospecto", "en_cola"]
_NO_DISPONIBLE = "Esta conversación no está disponible en tu bandeja."

# RN-20 y RN-14. Usar el mismo lead vigente en la bandeja, la ficha y el cierre.
LEAD_VIGENTE = f"""
    LEFT JOIN LATERAL ({PERIODO_EN_FECHA.format(fecha=FECHA_BOLIVIA)}) periodo_actual ON true
    LEFT JOIN lead vigente ON vigente.contacto_id = ct.id AND vigente.periodo_id = periodo_actual.id
"""
REVISION_FICHA = """
    concat_ws(':', ct.xmin::text, periodo_actual.id, vigente.id, vigente.xmin::text)
"""
_MENSAJES = """
    LEFT JOIN LATERAL (
        SELECT jsonb_agg(u ORDER BY u.creado_en, u.id) AS mensajes
        FROM (
            SELECT m.id, m.direccion, m.autor_tipo, autor.nombre AS autor,
                   m.tipo, m.texto, m.estado_entrega, m.creado_en, m.error_detalle
            FROM mensaje m LEFT JOIN usuario autor ON autor.id = m.autor_usuario_id
            WHERE m.conversacion_id = objetivo.id
              AND (m.direccion <> 'interna' OR :administradora OR cv.operador_id = :usuario)
              AND (CAST(:antes AS bigint) IS NULL OR (m.creado_en, m.id) < (
                SELECT cursor.creado_en, cursor.id FROM mensaje cursor
                WHERE cursor.id = :antes AND cursor.conversacion_id = objetivo.id
            ))
            ORDER BY m.creado_en DESC, m.id DESC
            LIMIT :cantidad
        ) u
    ) historial ON true
"""


class FilaBandeja(BaseModel):
    id: int
    contacto: str | None
    telefono: str | None
    linea: str
    linea_id: int
    sede: str | None
    estado: Estado
    propia: bool
    etapa: str | None
    ultimo_texto: str | None
    ultimo_tipo: str | None
    espera_desde: datetime | None
    primera_respuesta_vence_en: datetime | None
    ventana_vence_en: datetime | None


@router.get("/conversaciones")
def listar_conversaciones(
    respuesta: Response,
    usuario: UsuarioBandeja,
    sesion: Sesion,
    incluir_cola: bool = False,
    incluir_ajenas: bool = False,
) -> list[FilaBandeja]:
    respuesta.headers["Cache-Control"] = "no-store"
    filas = sesion.execute(
        text(
            f"""
            SELECT cv.id, ct.nombre AS contacto, ct.telefono_e164 AS telefono, l.nombre AS linea, l.id AS linea_id,
                   s.nombre AS sede, cv.estado, vigente.etapa, coalesce(cv.operador_id = :usuario, false) AS propia,
                   left(ultimo.texto, 160) AS ultimo_texto, ultimo.tipo AS ultimo_tipo,
                   CASE WHEN cv.estado <> 'esperando_prospecto'
                        THEN coalesce(cv.ultimo_entrante_en, cv.abierta_en) END AS espera_desde,
                   CASE WHEN cv.primera_respuesta_en IS NULL
                        THEN cv.primera_respuesta_vence_en END AS primera_respuesta_vence_en,
                   cv.ultimo_entrante_en + interval '24 hours' AS ventana_vence_en
            FROM conversacion cv
            JOIN contacto ct ON ct.id = cv.contacto_id
            JOIN linea l ON l.id = cv.linea_id
            LEFT JOIN lead ld ON ld.id = cv.lead_id
            LEFT JOIN sede s ON s.id = coalesce(l.sede_id, ld.sede_id)
            {LEAD_VIGENTE}
            LEFT JOIN LATERAL (
                SELECT m.texto, m.tipo, m.creado_en FROM mensaje m
                WHERE m.conversacion_id = cv.id AND m.direccion IN ('entrante', 'saliente')
                ORDER BY m.creado_en DESC, m.id DESC LIMIT 1
            ) ultimo ON true
            WHERE ({PROPIA_ACTIVA}) OR (:incluir_cola AND ({COLA_VISIBLE}))
               OR (:incluir_ajenas AND cv.operador_id IS NOT NULL AND ({AJENA_VISIBLE}))
            ORDER BY cv.estado = 'en_cola', cv.estado = 'esperando_prospecto',
                     CASE WHEN cv.estado = 'en_cola' THEN cv.prioridad END DESC,
                     CASE WHEN cv.estado = 'en_cola' THEN cv.abierta_en
                          WHEN cv.estado <> 'esperando_prospecto'
                          THEN coalesce(cv.ultimo_entrante_en, cv.abierta_en) END,
                     coalesce(ultimo.creado_en, cv.abierta_en) DESC, cv.id
            """
        ),
        {**acceso(usuario), "incluir_cola": incluir_cola, "incluir_ajenas": incluir_ajenas},
    ).mappings()
    return [FilaBandeja.model_validate(fila) for fila in filas]


class MensajeChat(BaseModel):
    id: int
    direccion: Literal["entrante", "saliente", "interna"]
    autor_tipo: Literal["prospecto", "operador", "ia", "sistema", "app"]
    autor: str | None
    tipo: str
    texto: str | None
    estado_entrega: Literal["recibido", "pendiente", "enviado", "entregado", "leido", "fallido"]
    creado_en: datetime
    error_detalle: str | None


class Anterior(BaseModel):
    id: int
    linea: str
    operador: str | None
    abierta_en: datetime
    motivo_cierre: str | None


class CambioEtapa(BaseModel):
    etapa_anterior: str | None
    etapa_nueva: str
    origen: str
    autor: str | None
    creado_en: datetime


class Ficha(BaseModel):
    telefono: str | None
    email: str | None
    tipo_contacto: str
    tutor: str | None
    periodo: str | None
    etapa: str | None
    carrera: str | None
    sede_lead: str | None
    anteriores: list[Anterior]
    editable: bool
    revision: str
    periodo_captacion: str | None
    completa: bool
    edad: int | None
    fecha_nacimiento: date | None
    sexo: str | None
    nivel_academico: str | None
    departamento_id: int | None
    departamento: str | None
    localidad: str | None
    tutor_parentesco: str | None
    tutor_telefono: str | None
    sede_id: int | None
    carrera_id: int | None
    carreras_adicionales: list[int]
    nombres_carreras_adicionales: list[str]
    intencion_inscripcion_en: datetime | None
    motivo_perdida: str | None
    motivo_perdida_detalle: str | None
    etapas_manuales: list[str]
    historial_etapas: list[CambioEtapa]


class ChatBandeja(BaseModel):
    contacto: str | None
    linea: str
    operador: str | None
    lectura: bool
    lectura_motivo: str | None
    acciones: AccionesDisponibles | None
    ventana_vence_en: datetime | None
    primera_respuesta_vence_en: datetime | None
    mensajes: list[MensajeChat]
    hay_anteriores: bool
    ficha: Ficha


@router.get("/conversaciones/{conversacion_id}")
def consultar_chat(
    conversacion_id: Id,
    respuesta: Response,
    usuario: UsuarioBandeja,
    sesion: Sesion,
    anterior: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None,
    antes: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None,
) -> ChatBandeja:
    limite = 50
    fila = (
        sesion.execute(
            text(
                f"""
            SELECT ct.nombre AS contacto, ct.telefono_e164 AS telefono, ct.email,
                   datos_contacto.edad, ct.fecha_nacimiento, ct.sexo, ct.nivel_academico, ct.localidad,
                   ct.departamento_id, d.nombre AS departamento,
                   CASE WHEN datos_contacto.edad < 18 THEN tutor.nombre END AS tutor,
                   CASE WHEN datos_contacto.edad < 18 THEN ct.tutor_parentesco END AS tutor_parentesco,
                   CASE WHEN datos_contacto.edad < 18 AND ({FICHA_EDITABLE})
                        THEN tutor.telefono_e164 END AS tutor_telefono,
                   vigente.etapa, CASE WHEN vigente.id IS NOT NULL THEN periodo_actual.codigo END AS periodo,
                   periodo_actual.codigo AS periodo_captacion, carrera.nombre AS carrera, sede.nombre AS sede_lead,
                   vigente.sede_id, vigente.carrera_id, mp.nombre AS motivo_perdida, vigente.motivo_perdida_detalle,
                   (SELECT min(li.intencion_inscripcion_en) FROM lead li WHERE li.contacto_id = ct.id)
                       AS intencion_inscripcion_en,
                   ARRAY(SELECT i.carrera_id FROM lead_interes i WHERE i.lead_id = vigente.id ORDER BY i.carrera_id)
                       AS carreras_adicionales,
                   ARRAY(SELECT ca.nombre FROM lead_interes i JOIN carrera ca ON ca.id = i.carrera_id
                         WHERE i.lead_id = vigente.id ORDER BY ca.nombre) AS nombres_carreras_adicionales,
                   coalesce(etapas.filas, '[]'::jsonb) AS historial_etapas,
                   (({FICHA_EDITABLE}) AND ct.fusionado_en_id IS NULL) AS editable,
                   {REVISION_FICHA} AS revision,
                   (nullif(btrim(ct.nombre), '') IS NOT NULL AND ct.sexo IS NOT NULL AND datos_contacto.edad IS NOT NULL
                    AND vigente.sede_id IS NOT NULL AND vigente.carrera_id IS NOT NULL) AS completa,
                   linea_chat.nombre AS linea, operador.nombre AS operador,
                   CASE WHEN objetivo.id <> cv.id THEN 'Conversación anterior · Solo lectura'
                        WHEN cv.estado = 'en_cola' THEN 'Conversación en cola · Solo lectura'
                        WHEN cv.operador_id <> :usuario THEN 'Solo el operador asignado puede responder.'
                        END AS lectura_motivo,
                   {DATOS_ACCIONES},
                   CASE WHEN objetivo.id = cv.id AND l.activa AND l.canal = 'whatsapp'
                        THEN cv.ultimo_entrante_en + interval '24 hours' END AS ventana_vence_en,
                   CASE WHEN objetivo.id = cv.id AND cv.primera_respuesta_en IS NULL
                        THEN cv.primera_respuesta_vence_en END AS primera_respuesta_vence_en,
                   coalesce(historial.mensajes, '[]'::jsonb) AS mensajes,
                   coalesce(anteriores.filas, '[]'::jsonb) AS anteriores
            FROM conversacion cv
            JOIN contacto ct ON ct.id = cv.contacto_id
            JOIN linea l ON l.id = cv.linea_id
            JOIN conversacion objetivo ON objetivo.id = coalesce(:anterior, cv.id)
               AND (objetivo.id = cv.id OR (objetivo.contacto_id = ct.id AND objetivo.estado = 'cerrada'))
            JOIN linea linea_chat ON linea_chat.id = objetivo.linea_id
            LEFT JOIN lead ld ON ld.id = cv.lead_id
            LEFT JOIN usuario operador ON operador.id = objetivo.operador_id
            LEFT JOIN contacto tutor ON tutor.id = ct.tutor_contacto_id
            LEFT JOIN departamento d ON d.id = ct.departamento_id
            CROSS JOIN LATERAL (
                SELECT fn_edad_actual(ct.fecha_nacimiento, ct.edad_declarada, ct.edad_declarada_en) AS edad
            ) datos_contacto
            {LEAD_VIGENTE}
            LEFT JOIN carrera ON carrera.id = vigente.carrera_id
            LEFT JOIN sede ON sede.id = vigente.sede_id
            LEFT JOIN motivo_perdida mp ON mp.id = vigente.motivo_perdida_id
            LEFT JOIN LATERAL (
                SELECT jsonb_agg(jsonb_build_object(
                    'etapa_anterior', h.etapa_anterior, 'etapa_nueva', h.etapa_nueva,
                    'origen', h.origen, 'autor', u.nombre, 'creado_en', h.creado_en
                ) ORDER BY h.creado_en DESC, h.id DESC) AS filas
                FROM lead_etapa_historial h LEFT JOIN usuario u ON u.id = h.usuario_id
                WHERE h.lead_id = vigente.id
            ) etapas ON true
            {_MENSAJES}
            LEFT JOIN LATERAL (
                SELECT jsonb_agg(h ORDER BY h.abierta_en DESC, h.id DESC) AS filas
                FROM (
                    SELECT ac.id, ac.abierta_en, al.nombre AS linea, au.nombre AS operador, ac.motivo_cierre
                    FROM conversacion ac
                    JOIN linea al ON al.id = ac.linea_id LEFT JOIN usuario au ON au.id = ac.operador_id
                    WHERE ac.contacto_id = ct.id AND ac.estado = 'cerrada'
                ) h
            ) anteriores ON true
            WHERE cv.id = :conversacion AND (({PROPIA_ACTIVA}) OR ({COLA_VISIBLE}) OR ({AJENA_VISIBLE}))
            """
            ),
            {
                **acceso(usuario),
                "conversacion": conversacion_id,
                "cantidad": limite + 1,
                "anterior": anterior,
                "antes": antes,
            },
        )
        .mappings()
        .one_or_none()
    )
    if fila is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, _NO_DISPONIBLE)

    respuesta.headers["Cache-Control"] = "no-store"
    mensajes = fila["mensajes"]
    return ChatBandeja.model_validate(
        {
            **fila,
            "lectura": fila["lectura_motivo"] is not None,
            "acciones": acciones_disponibles(fila, usuario) if anterior is None else None,
            "mensajes": mensajes[-limite:],
            "hay_anteriores": len(mensajes) > limite,
            "ficha": {
                **fila,
                "editable": bool(fila["editable"] and anterior is None),
                "etapas_manuales": [etapa for etapa, origenes in MANUALES.items() if fila["etapa"] in origenes],
            },
        }
    )
