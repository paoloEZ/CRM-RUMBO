"""Prioridad del cruce exacto y compatibilidad con contactos guardados por T-10."""

from base64 import b64encode
from datetime import date
from hashlib import sha256

from sqlalchemy import text

from app.modulos.importaciones.confirmacion import Confirmacion, confirmar
from app.modulos.importaciones.cruce_inscritos import (
    ContactoCruce,
    CruceInscrito,
    clave_reimportacion,
    cruzar_inscritos,
)
from app.modulos.importaciones.inscritos import Captacion, leer_inscritos

CAPTACION = Captacion(date(2026, 11, 1), date(2026, 12, 31), date(2026, 12, 22))


def test_prioridad_y_salida_ante_homonimos_o_datos_insuficientes():
    csv = (
        "Nombre;CI;Celular;Fecha de Nacimiento\n"
        "Prueba Ficticia; 00-fict-a ;70001101;01/01/2001\n"
        "Prueba Ficticia;FICT-C;70001101;01/01/2001\n"
        "Prueba Fictícia;;sin teléfono;01/01/2001\n"
        "Prueba sin coincidencia;;24001101;\n"
        "Prueba Homónima;;70001102;02/02/2002\n"
        "Prueba Homónima;;;02/02/2002\n"
        "Prueba Ficticia;;;\n"
    ).encode()
    contactos = [
        ContactoCruce(10, ci="00-FICT-A"),
        ContactoCruce(20, telefono_e164="+59170001101"),
        ContactoCruce(30, nombre="  PRUEBA FICTICIA ", fecha_nacimiento=date(2001, 1, 1)),
        ContactoCruce(40, nombre="Prueba sin coincidencia", telefono_e164="+59124001101"),
        ContactoCruce(50, nombre="Prueba homonima", fecha_nacimiento=date(2002, 2, 2)),
        ContactoCruce(60, nombre="Prueba Homónima", fecha_nacimiento=date(2002, 2, 2)),
        ContactoCruce(70, telefono_e164="+59170001102"),
    ]
    inscritos = leer_inscritos(csv, "csv", captacion=CAPTACION).inscritos
    assert cruzar_inscritos(inscritos, contactos) == [
        CruceInscrito(2, "automatico", "ci", 10),
        CruceInscrito(3, "automatico", "telefono", 20),
        CruceInscrito(4, "automatico", "nombre_fecha_nacimiento", 30),
        CruceInscrito(5, "sin_coincidencia"),
        CruceInscrito(6, "automatico", "telefono", 70),
        CruceInscrito(7, "revision", "nombre_fecha_nacimiento", candidatos=(50, 60)),
        CruceInscrito(8, "sin_coincidencia"),
    ]


def test_claves_de_reimportacion_separan_periodos_e_identidades():
    archivo = (
        "Nombre;CI;Celular\n"
        "Prueba Uno; FICT-A ;70001101\n"
        "Prueba Nombre Corregido;fict-a;70001102\n"
        "Prueba Homónima;;70001103\n"
        "PRUEBA HOMONIMA;;+59170001103\n"
        "Prueba Homónima;;70001104\n"
        "Prueba Ficticia;;24001101\n"
        "Prueba Ficticia;;\n"
    ).encode()
    uno, dos, tres, cuatro, cinco, seis, siete = leer_inscritos(archivo, "csv", captacion=CAPTACION).inscritos
    assert clave_reimportacion(uno, 1) == clave_reimportacion(dos, 1) == (1, "ci", "FICT-A")
    assert clave_reimportacion(tres, 1) == clave_reimportacion(cuatro, 1)
    assert clave_reimportacion(tres, 1) != clave_reimportacion(cinco, 1)
    assert clave_reimportacion(tres, 1) != clave_reimportacion(tres, 2)
    assert clave_reimportacion(seis, 1) == (1, "telefono_nombre", "+59124001101", "prueba ficticia")
    assert clave_reimportacion(siete, 1) == (1, "telefono_nombre", "", "prueba ficticia")


def test_cruce_usa_altas_de_t10_y_conserva_el_filtro_de_telefonos_probables(sesion):
    autora = sesion.scalar(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Prueba Ficticia', 'cruce.t11@rumbo.test', 'hash-ficticio', 'administradora') RETURNING id"
        )
    )
    periodo = sesion.scalar(text("SELECT id FROM crm.periodo WHERE codigo = '1/2027'"))
    contactos_csv = b"Nombre;Telefono\nPrueba Uno;70001111\nPrueba Dos;24001111\n"
    solicitud = Confirmacion(
        archivo=b64encode(contactos_csv).decode(),
        huella=sha256(contactos_csv).hexdigest(),
        formato="csv",
        nombre_archivo="prueba-t11-contactos.csv",
        fila_encabezado=1,
        mapeo={1: "nombre", 2: "telefono"},
        periodo_id=periodo,
        campania_nueva="Campaña Ficticia T11",
        etiqueta="Base: Compatibilidad T11",
        telefonos_confirmados={3},
    )
    resumen = confirmar(sesion, solicitud, autora)
    assert resumen["nuevas"] == 2
    candidatos = sesion.execute(
        text(
            "SELECT c.id, c.nombre, c.ci, c.telefono_e164, c.fecha_nacimiento FROM crm.contacto c "
            "JOIN crm.importacion_fila f ON f.contacto_id = c.id WHERE f.importacion_id = :id"
        ),
        {"id": resumen["id"]},
    ).mappings()
    contactos = [ContactoCruce(**fila) for fila in candidatos]
    id_valido = next(contacto.id for contacto in contactos if contacto.telefono_e164 == "+59170001111")
    inscritos_csv = b"Nombre;Celular\nPrueba Uno;70001111\nPrueba Dos;24001111\n"
    inscritos = leer_inscritos(inscritos_csv, "csv", captacion=CAPTACION).inscritos

    assert cruzar_inscritos(inscritos, contactos) == [
        CruceInscrito(2, "automatico", "telefono", id_valido),
        CruceInscrito(3, "sin_coincidencia"),
    ]
    assert (
        sesion.scalar(text("SELECT count(*) FROM crm.inscrito WHERE periodo_id = :periodo"), {"periodo": periodo}) == 0
    )
