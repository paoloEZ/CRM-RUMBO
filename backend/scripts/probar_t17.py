"""Ejercita los flujos de T-17 con dos operadores ficticios en Docker aislado."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.canales.meta.eventos import Entrante, Lectura  # noqa: E402
from app.modulos.bandeja.asignacion import asignar_conversacion, bloquear_reparto  # noqa: E402
from app.modulos.bandeja.mensajes import registrar_respuesta  # noqa: E402
from app.modulos.bandeja.recepcion import procesar  # noqa: E402
from app.modulos.bandeja.temporizadores import cerrar_por_inactividad, procesar_temporizadores  # noqa: E402
from app.nucleo.bd import cerrar_motor, obtener_motor  # noqa: E402
from app.nucleo.config import obtener_config  # noqa: E402

AHORA = datetime(2026, 12, 21, 15, tzinfo=UTC)
LINEA = "T17-validacion-local"
PERSONA = "T17-contacto-ficticio"


def disponible(sesion: Session, usuario_id: int, momento: datetime) -> None:
    sesion.execute(
        text("UPDATE usuario SET estado_disponibilidad = 'disponible', ultima_senal_en = :ahora WHERE id = :id"),
        {"id": usuario_id, "ahora": momento},
    )


def crear_y_asignar(sesion: Session, primero: int, segundo: int) -> None:
    sede = sesion.execute(
        text(
            "INSERT INTO sede (nombre, departamento_id, ciudad) "
            "SELECT 'Sede ficticia T-17', min(id), 'Ciudad de prueba' FROM departamento RETURNING id"
        )
    ).scalar_one()
    sesion.execute(
        text("INSERT INTO usuario_sede (usuario_id, sede_id) VALUES (:a, :s), (:b, :s)"),
        {"a": primero, "b": segundo, "s": sede},
    )
    linea = sesion.execute(
        text(
            "INSERT INTO linea (canal, nombre, externo_id, sede_id, es_prueba) "
            "VALUES ('whatsapp', 'WhatsApp de prueba', :linea, :sede, true) RETURNING id"
        ),
        {"linea": LINEA, "sede": sede},
    ).scalar_one()
    contacto = sesion.execute(
        text("INSERT INTO contacto (nombre) VALUES ('Prospecto ficticio T-17') RETURNING id")
    ).scalar_one()
    sesion.execute(
        text("INSERT INTO contacto_identidad (contacto_id, canal, externo_id) VALUES (:id, 'whatsapp', :persona)"),
        {"id": contacto, "persona": PERSONA},
    )
    cid = sesion.execute(
        text("INSERT INTO conversacion (contacto_id, linea_id, abierta_en) VALUES (:c, :l, :ahora) RETURNING id"),
        {"c": contacto, "l": linea, "ahora": AHORA},
    ).scalar_one()
    disponible(sesion, primero, AHORA)
    if asignar_conversacion(sesion, cid, ahora=AHORA) != primero:
        raise ValueError("La conversación ficticia no quedó con el funcionario 1.")


def ejecutar(sesion: Session, paso: str) -> None:
    usuarios = (
        sesion.execute(
            text(
                "SELECT id FROM usuario WHERE activo AND rol = 'operador' "
                "AND email IN ('funcionario1@rumbo.test', 'funcionario2@rumbo.test') ORDER BY email"
            )
        )
        .scalars()
        .all()
    )
    if len(usuarios) != 2:
        raise ValueError("Crea primero los dos operadores de prueba con crear_usuarios_prueba.py.")
    primero, segundo = usuarios
    bloquear_reparto(sesion)
    conversacion = sesion.execute(
        text(
            "SELECT c.id, c.estado, c.operador_id, c.primera_respuesta_vence_en AS vence, c.ultimo_entrante_en "
            "FROM conversacion c JOIN linea l ON l.id = c.linea_id WHERE l.externo_id = :linea AND l.es_prueba"
        ),
        {"linea": LINEA},
    ).one_or_none()
    if paso == "asignar":
        if conversacion is not None:
            raise ValueError("El escenario ya existe. Usa un proyecto de prueba nuevo para repetirlo.")
        crear_y_asignar(sesion, primero, segundo)
        return
    if conversacion is None:
        raise ValueError("Ejecuta primero el paso asignar.")

    if paso == "mensaje" and conversacion.operador_id == primero and conversacion.estado == "asignada":
        mensaje = Entrante(
            linea_externo_id=LINEA,
            persona_id=PERSONA,
            telefono=None,
            nombre_perfil=None,
            username=None,
            externo_id="wamid.T17.validacion",
            momento=AHORA + timedelta(seconds=1),
            tipo="texto",
            texto="Mensaje ficticio T-17",
            anuncio_id=None,
            payload={},
        )
        if procesar(sesion, Lectura(entrantes=[mensaje])).get("entrante_guardado") != 1:
            raise ValueError("El mensaje de validación ya se guardó.")
        return
    if (
        paso == "reasignar"
        and conversacion.operador_id == primero
        and conversacion.vence
        and conversacion.ultimo_entrante_en
    ):
        disponible(sesion, primero, conversacion.vence)
        disponible(sesion, segundo, conversacion.vence)
        procesar_temporizadores(sesion, ahora=conversacion.vence)
        destino = sesion.scalar(text("SELECT operador_id FROM conversacion WHERE id = :id"), {"id": conversacion.id})
        if destino != segundo:
            raise ValueError("La conversación ficticia no quedó con el funcionario 2.")
        return
    if (
        paso == "cerrar"
        and conversacion.operador_id == segundo
        and conversacion.ultimo_entrante_en
        and conversacion.vence
    ):
        if conversacion.estado != "asignada":
            raise ValueError("La conversación ya se cerró o cambió de estado.")
        registrar_respuesta(sesion, conversacion.id, conversacion.vence)
        horas = sesion.scalar(text("SELECT valor FROM parametro WHERE clave = 'cierre.inactividad_horas'"))
        cierre = max(conversacion.vence, conversacion.ultimo_entrante_en + timedelta(hours=horas))
        if cerrar_por_inactividad(sesion, ahora=cierre) != 1:
            raise ValueError("Se esperaba cerrar una conversación ficticia.")
        return
    raise ValueError("El escenario requiere los pasos en orden: asignar, mensaje, reasignar, cerrar.")


def main() -> int:
    lector = argparse.ArgumentParser(description="Comprueba los avisos de T-17 con datos ficticios.")
    lector.add_argument("paso", choices=("asignar", "mensaje", "reasignar", "cerrar"))
    paso = lector.parse_args().paso
    if obtener_config().entorno != "pruebas":
        lector.error("Levanta un proyecto Docker aislado con ENTORNO=pruebas.")
    try:
        with Session(obtener_motor()) as sesion, sesion.begin():
            ejecutar(sesion, paso)
    except ValueError as error:
        lector.error(str(error))
    finally:
        cerrar_motor()
    print(f"Paso confirmado: {paso}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
