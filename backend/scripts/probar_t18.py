"""Prepara una bandeja ficticia y aplica un eco y un estado para la validación local."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.canales.meta.eventos import EcoApp, EstadoEntrega, Lectura  # noqa: E402
from app.modulos.bandeja.recepcion import procesar  # noqa: E402
from app.nucleo.bd import cerrar_motor, obtener_motor  # noqa: E402
from app.nucleo.config import obtener_config  # noqa: E402

LINEA = "18061801"
PERSONA = "T18-contacto-ficticio"
EXTERNO = "wamid.T18.eco.ficticio"


def preparar(sesion: Session) -> None:
    with sesion.begin():
        operador = sesion.scalar(text("SELECT id FROM usuario WHERE email = 'funcionario1@rumbo.test' AND activo"))
        if operador is None:
            raise ValueError("Crea primero los usuarios de prueba.")
        if sesion.scalar(text("SELECT 1 FROM linea WHERE canal = 'whatsapp' AND externo_id = :id"), {"id": LINEA}):
            raise ValueError("La bandeja ficticia ya existe en este proyecto de Docker.")
        linea = sesion.scalar(
            text(
                "INSERT INTO linea (canal, nombre, externo_id, es_prueba) "
                "VALUES ('whatsapp', 'WhatsApp ficticio T-18', :externo, true) RETURNING id"
            ),
            {"externo": LINEA},
        )
        contacto = sesion.scalar(
            text(
                "INSERT INTO contacto (nombre, telefono_e164, tipo) "
                "VALUES ('Prospecto ficticio T-18', '+59170001801', 'prospecto') RETURNING id"
            )
        )
        vigencia = sesion.scalar(
            text(
                "SELECT id FROM periodo WHERE (now() AT TIME ZONE 'America/La_Paz')::date "
                "BETWEEN captacion_desde AND captacion_hasta ORDER BY captacion_desde DESC LIMIT 1"
            )
        )
        if vigencia is None:
            vigencia = sesion.scalar(
                text(
                    "INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) "
                    "VALUES ('1/2099', current_date - 1, current_date + 1) RETURNING id"
                )
            )
        lead = sesion.scalar(
            text("INSERT INTO lead (contacto_id, periodo_id) VALUES (:ct, :p) RETURNING id"),
            {"ct": contacto, "p": vigencia},
        )
        sesion.execute(
            text("INSERT INTO contacto_identidad (contacto_id, canal, externo_id) VALUES (:ct, 'whatsapp', :persona)"),
            {"ct": contacto, "persona": PERSONA},
        )
        sesion.execute(
            text(
                """
                WITH actual AS (
                    INSERT INTO conversacion
                        (contacto_id, linea_id, lead_id, operador_id, estado,
                         ultimo_entrante_en, primera_respuesta_vence_en)
                    VALUES (:ct, :l, :lead, :u, 'asignada', now(), now() + interval '10 minutes')
                    RETURNING id
                ), pasada AS (
                    INSERT INTO conversacion
                        (contacto_id, linea_id, operador_id, estado, abierta_en, cerrada_en, motivo_cierre)
                    VALUES (:ct, :l, :u, 'cerrada', now() - interval '2 days', now() - interval '1 day', 'resuelta')
                    RETURNING id
                ), otro AS (
                    INSERT INTO contacto (nombre) VALUES ('Contacto ficticio en cola') RETURNING id
                ), cola AS (
                    INSERT INTO conversacion (contacto_id, linea_id) SELECT id, :l FROM otro RETURNING id
                )
                INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en)
                SELECT id, 'entrante', 'prospecto', 'Consulta ficticia T-18', now() FROM actual
                UNION ALL
                SELECT id, 'entrante', 'prospecto', 'Consulta anterior ficticia', now() - interval '2 days' FROM pasada
                UNION ALL
                SELECT id, 'entrante', 'prospecto', 'Consulta ficticia en espera de asignación', now() FROM cola
                """
            ),
            {"ct": contacto, "l": linea, "lead": lead, "u": operador},
        )
    print("Bandeja ficticia lista.")


def main() -> None:
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("paso", choices=["preparar", "eco", "entrega"])
    paso = argumentos.parse_args().paso
    if obtener_config().entorno != "pruebas":
        raise SystemExit("Usa un proyecto de Docker aislado con ENTORNO=pruebas.")
    try:
        with Session(obtener_motor()) as sesion:
            if paso == "preparar":
                preparar(sesion)
            elif paso == "eco":
                eco = EcoApp(
                    LINEA, PERSONA, None, EXTERNO, datetime.now(UTC), "texto", "Eco ficticio de WhatsApp Business", {}
                )
                print(procesar(sesion, Lectura(ecos=[eco])))
            else:
                estado = EstadoEntrega(LINEA, EXTERNO, "entregado", datetime.now(UTC))
                print(procesar(sesion, Lectura(estados=[estado])))
    except ValueError as error:
        raise SystemExit(str(error)) from None
    finally:
        cerrar_motor()


if __name__ == "__main__":
    main()
