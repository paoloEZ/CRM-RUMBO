"""Respuesta por WhatsApp desde una conversación asignada (T-13)."""

import binascii
import json
import re
from base64 import b64decode
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.canales.meta import envio as meta
from app.modulos.bandeja.avisos import Aviso, notificar_conversacion
from app.modulos.bandeja.mensajes import bloquear_envio_linea, registrar_respuesta
from app.modulos.leads.etapas import FECHA_BOLIVIA, PERIODO_EN_FECHA, cambiar_etapa
from app.modulos.repositorio import articulo_enviado
from app.nucleo.autenticacion import UsuarioActual, requiere_rol
from app.nucleo.bd import obtener_sesion
from app.nucleo.config import obtener_config

router = APIRouter(prefix="/bandeja", tags=["bandeja"])


class DatosEnvio(BaseModel):
    model_config = ConfigDict(extra="forbid")
    articulo_version_id: Annotated[int, Field(gt=0, le=2**63 - 1)] | None = None


class EnvioTexto(DatosEnvio):
    tipo: Literal["texto"]
    texto: str = Field(min_length=1, max_length=4096, pattern=r"\S")

    def para_meta(self) -> dict:
        return {"type": "text", "text": {"body": self.texto}}


class EnvioImagen(DatosEnvio):
    tipo: Literal["imagen"]
    texto: str | None = Field(default=None, max_length=1024)
    imagen_meta_id: str | None = Field(default=None, pattern=r"^[0-9]{1,40}$")
    imagen_url: HttpUrl | None = None
    imagen_base64: str | None = Field(default=None, min_length=4, max_length=4 * ((5_000_000 + 2) // 3))
    imagen_mime: Literal["image/png", "image/jpeg"] | None = None

    @model_validator(mode="after")
    def validar_imagen(self) -> Self:
        if sum(opcion is not None for opcion in (self.imagen_meta_id, self.imagen_url, self.imagen_base64)) != 1:
            raise ValueError("Indica un único origen para la imagen.")
        if (self.imagen_base64 is None) != (self.imagen_mime is None):
            raise ValueError("Indica el formato del archivo adjunto.")
        if self.imagen_url and (
            self.imagen_url.scheme != "https" or self.imagen_url.username or self.imagen_url.password
        ):
            raise ValueError("La URL de la imagen debe usar HTTPS y carecer de credenciales.")
        return self

    def adjunto(self) -> bytes:
        assert self.imagen_base64 is not None
        firma = b"\x89PNG\r\n\x1a\n" if self.imagen_mime == "image/png" else b"\xff\xd8\xff"
        try:
            imagen = b64decode(self.imagen_base64, validate=True)
        except (ValueError, binascii.Error):
            imagen = b""
        if not imagen.startswith(firma) or len(imagen) <= len(firma) or len(imagen) > 5_000_000:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Adjunta una imagen PNG o JPEG de hasta 5 MB.")
        return imagen

    def para_meta(self, adjunto_id: str | None = None) -> dict:
        imagen_id = adjunto_id or self.imagen_meta_id
        imagen = {"id": imagen_id} if imagen_id else {"link": str(self.imagen_url)}
        if self.texto:
            imagen["caption"] = self.texto
        return {"type": "image", "image": imagen}


Envio = Annotated[EnvioTexto | EnvioImagen, Field(discriminator="tipo")]


class MensajeEnviado(BaseModel):
    id: int
    tipo: Literal["texto", "imagen"]
    texto: str | None
    estado_entrega: Literal["enviado", "pendiente", "fallido"]
    error_detalle: str | None


def _destino(bsuid: str | None, telefono: str | None, *, preferir_telefono: bool = False) -> dict[str, str]:
    if telefono and (preferir_telefono or not bsuid) and re.fullmatch(r"\+?[1-9][0-9]{7,14}", telefono):
        return {"to": telefono.lstrip("+")}
    if bsuid and re.fullmatch(r"[A-Z]{2}\.(?:ENT\.)?[A-Za-z0-9]{1,128}", bsuid):
        return {"recipient": bsuid}
    raise HTTPException(status.HTTP_409_CONFLICT, "La conversación no tiene un destinatario de WhatsApp válido.")


def _atribuir_articulo(
    sesion: Session, contacto_id: int, usuario_id: int, momento: datetime, *, informar: bool
) -> None:
    periodo = PERIODO_EN_FECHA.format(fecha=FECHA_BOLIVIA)
    lead = sesion.execute(
        text(
            f"""
            SELECT l.id, l.etapa, l.operador_ultimo_id,
                   l.sede_id IS NOT NULL AND l.carrera_id IS NOT NULL AS completo
            FROM lead l JOIN ({periodo}) p ON p.id = l.periodo_id
            WHERE l.contacto_id = :contacto AND l.etapa <> 'inscrito'
            FOR UPDATE OF l
            """
        ),
        {"contacto": contacto_id},
    ).one_or_none()
    if lead is None:
        return
    if lead.operador_ultimo_id != usuario_id:
        sesion.execute(
            text("UPDATE lead SET operador_ultimo_id = :usuario WHERE id = :id"),
            {"usuario": usuario_id, "id": lead.id},
        )
    if informar and lead.etapa == "calificado" and lead.completo:
        cambiar_etapa(sesion, lead.id, "informado", "sistema", usuario_id=usuario_id, ahora=momento)


@router.post(
    "/conversaciones/{conversacion_id}/mensajes",
    response_model=MensajeEnviado,
    status_code=status.HTTP_201_CREATED,
)
def enviar_mensaje(
    conversacion_id: Annotated[int, Path(gt=0)],
    envio: Envio,
    usuario: Annotated[UsuarioActual, Depends(requiere_rol("operador", "administradora"))],
    sesion: Annotated[Session, Depends(obtener_sesion)],
) -> MensajeEnviado:
    conversacion = (
        sesion.execute(
            text(
                """
            SELECT c.operador_id, c.estado, c.ultimo_entrante_en, c.contacto_id, ct.tipo AS tipo_contacto,
                   l.externo_id AS linea,
                   l.canal, l.activa, l.es_prueba, ct.telefono_e164 AS telefono
            FROM conversacion c
            JOIN linea l ON l.id = c.linea_id
            JOIN contacto ct ON ct.id = c.contacto_id
            WHERE c.id = :id
            FOR UPDATE OF c
            """
            ),
            {"id": conversacion_id},
        )
        .mappings()
        .one_or_none()
    )
    if conversacion is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversación no encontrada.")
    if conversacion["operador_id"] != usuario.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo puedes responder conversaciones asignadas a tu usuario.")
    linea = conversacion["linea"]
    if conversacion["estado"] == "cerrada" or conversacion["canal"] != "whatsapp" or not conversacion["activa"]:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta conversación no está abierta en una línea activa de WhatsApp."
        )
    config = obtener_config()
    if not config.meta_whatsapp_token or not re.fullmatch(r"[0-9]+", linea):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "La línea de WhatsApp no está configurada para enviar."
        )

    bloquear_envio_linea(sesion, linea)
    momento = datetime.now(UTC)
    ultimo_entrante = conversacion["ultimo_entrante_en"]
    if not ultimo_entrante or momento >= ultimo_entrante + timedelta(hours=24):
        raise HTTPException(status.HTTP_409_CONFLICT, "La ventana de WhatsApp de 24 horas está cerrada.")
    # Buscar el destinatario después de bloquear la conversación, con una nueva lectura.
    datos_entrante = (
        sesion.execute(
            text(
                "SELECT payload FROM mensaje WHERE conversacion_id = :id AND direccion = 'entrante' "
                "ORDER BY creado_en DESC, id DESC LIMIT 1"
            ),
            {"id": conversacion_id},
        ).scalar_one_or_none()
        or {}
    )
    telefono_entrante = datos_entrante.get("from")
    # La lista de destinatarios de la línea de prueba de Meta se registra por teléfono.
    destinatario = _destino(
        datos_entrante.get("from_user_id"),
        telefono_entrante or conversacion["telefono"],
        preferir_telefono=conversacion["es_prueba"] and bool(telefono_entrante),
    )
    tipo_articulo = None
    if envio.articulo_version_id is not None:
        tipo_articulo = articulo_enviado(sesion, envio.articulo_version_id, envio.texto or "")
    if isinstance(envio, EnvioImagen) and envio.imagen_base64 is not None:
        assert envio.imagen_mime is not None
        try:
            media_id = meta.cargar_imagen(config, linea, envio.adjunto(), envio.imagen_mime)
        except meta.ErrorEnvio as fallo:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(fallo)) from None
        contenido = envio.para_meta(media_id)
    else:
        contenido = envio.para_meta()

    externo = error = None
    estado: Literal["enviado", "pendiente", "fallido"] = "enviado"
    try:
        externo = meta.enviar(config, linea, destinatario, contenido)
    except meta.ErrorEnvio as fallo:
        estado = "pendiente" if fallo.incierto else "fallido"
        error = str(fallo)

    id_mensaje = sesion.execute(
        text(
            "INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, autor_usuario_id, tipo, "
            "texto, externo_id, estado_entrega, error_detalle, creado_en, payload, articulo_version_id) "
            "VALUES (:conversacion, 'saliente', 'operador', :autor, :tipo, :texto, :externo, "
            ":estado, :error, :momento, CAST(:payload AS jsonb), :articulo) RETURNING id"
        ),
        {
            "conversacion": conversacion_id,
            "autor": usuario.id,
            "tipo": envio.tipo,
            "texto": envio.texto,
            "externo": externo,
            "estado": estado,
            "error": error,
            "momento": momento,
            "payload": json.dumps({"image": contenido["image"]}) if envio.tipo == "imagen" else None,
            "articulo": envio.articulo_version_id if estado == "enviado" else None,
        },
    ).scalar_one()
    if estado == "enviado":
        registrar_respuesta(sesion, conversacion_id, momento)
        if tipo_articulo is None:
            sesion.execute(
                text(
                    """
                    UPDATE lead ld SET operador_ultimo_id = :usuario
                    FROM conversacion cv WHERE cv.id = :id AND ld.id = cv.lead_id AND ld.etapa <> 'inscrito'
                      AND ld.operador_ultimo_id IS DISTINCT FROM :usuario
                    """
                ),
                {"usuario": usuario.id, "id": conversacion_id},
            )
        else:
            _atribuir_articulo(
                sesion,
                conversacion["contacto_id"],
                usuario.id,
                momento,
                informar=tipo_articulo in ("ficha_carrera", "promocion")
                and conversacion["tipo_contacto"] == "prospecto",
            )
    notificar_conversacion(sesion, conversacion_id, Aviso.CHAT)
    sesion.commit()
    return MensajeEnviado(id=id_mensaje, tipo=envio.tipo, texto=envio.texto, estado_entrega=estado, error_detalle=error)
