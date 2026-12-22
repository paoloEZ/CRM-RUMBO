"""Coincidencias y confirmaciones de alias con PostgreSQL real (T-34, RN-43)."""

import pytest
from sqlalchemy import text

from app.modulos.catalogos import CatalogoImportacion, ErrorAlias, ResolucionCatalogo


@pytest.fixture
def administradora(sesion):
    return sesion.scalar(
        text(
            "INSERT INTO crm.usuario (nombre, email, hash_contrasena, rol) "
            "VALUES ('Prueba Ficticia', 'alias@rumbo.test', 'hash-ficticio', 'administradora') RETURNING id"
        )
    )


def test_nombre_normalizado_precede_al_alias_del_mismo_texto(sesion):
    id_sede = sesion.scalar(text("SELECT id FROM crm.sede WHERE nombre = 'Guayaramerín'"))
    sesion.execute(
        text(
            "INSERT INTO crm.alias_catalogo (tipo, texto_normalizado, ref_id) "
            "SELECT 'sede', 'guayaramerin', id FROM crm.sede WHERE nombre = 'Cochabamba'"
        )
    )
    catalogo = CatalogoImportacion(sesion, "sede")
    assert id_sede is not None
    assert catalogo.resolver("  ¡GUAYARAMERÍN!  ") == ResolucionCatalogo("exacta", id_sede)


def test_campus_florida_y_alias_de_carrera_provienen_de_las_semillas(sesion):
    sede_id = sesion.scalar(text("SELECT id FROM crm.sede WHERE nombre = 'Cochabamba'"))
    carrera_id = sesion.scalar(text("SELECT id FROM crm.carrera WHERE nombre = 'Medicina Veterinaria y Zootecnia'"))
    assert sede_id is not None and carrera_id is not None
    assert CatalogoImportacion(sesion, "sede").resolver("CAMPUS FLORIDA") == ResolucionCatalogo("alias", sede_id)
    assert CatalogoImportacion(sesion, "carrera").resolver("MED.VET. Y ZOO") == ResolucionCatalogo("alias", carrera_id)


@pytest.mark.parametrize(
    ("tipo", "sentencia"),
    [
        ("linea", "INSERT INTO crm.linea (canal, nombre, externo_id) VALUES ('whatsapp', :nombre, 'ficticio-t34')"),
        ("unidad_educativa", "INSERT INTO crm.unidad_educativa (nombre) VALUES (:nombre)"),
        ("medio_conocimiento", "INSERT INTO crm.medio_conocimiento (nombre) VALUES (:nombre)"),
    ],
)
def test_cada_catalogo_aprende_solo_sus_alias(sesion, administradora, tipo, sentencia):
    ref_id = sesion.scalar(text(f"{sentencia} RETURNING id"), {"nombre": "Catálogo Ficticio"})
    catalogo = CatalogoImportacion(sesion, tipo)

    assert catalogo.resolver("catálogo   ficticio") == ResolucionCatalogo("exacta", ref_id)
    assert catalogo.resolver("Prueba Alías") == ResolucionCatalogo("desconocida")
    catalogo.confirmar_alias("Prueba Alías", ref_id, administradora)
    assert catalogo.resolver("PRUEBA ALIAS!") == ResolucionCatalogo("alias", ref_id)
    assert CatalogoImportacion(sesion, tipo).resolver("prueba alias") == ResolucionCatalogo("alias", ref_id)
    assert CatalogoImportacion(sesion, "sede").resolver("prueba alias") == ResolucionCatalogo("desconocida")


@pytest.mark.parametrize("valor", [None, "", "  ¡ÓTROS!  ", "  ...  "])
def test_valor_vacio_distinto_de_texto_desconocido(sesion, valor):
    catalogo = CatalogoImportacion(sesion, "carrera")
    assert catalogo.resolver(valor) == ResolucionCatalogo("sin_valor")
    assert catalogo.resolver("Mecidina") == ResolucionCatalogo("desconocida")


def test_confirma_sin_valor_y_rechaza_cambiar_el_destino(sesion, administradora):
    carrera_id = sesion.scalar(text("SELECT id FROM crm.carrera WHERE nombre = 'Medicina'"))
    catalogo = CatalogoImportacion(sesion, "carrera")
    otra_vista = CatalogoImportacion(sesion, "carrera")

    catalogo.confirmar_alias("Por definir", None, administradora)
    otra_vista.confirmar_alias("  POR. DEFINIR  ", None, administradora)
    with pytest.raises(ErrorAlias, match="otro alias"):
        otra_vista.confirmar_alias("Por definir", carrera_id, administradora)

    fila = sesion.execute(
        text(
            "SELECT ref_id, creado_por FROM crm.alias_catalogo "
            "WHERE tipo = 'carrera' AND texto_normalizado = 'por definir'"
        )
    ).one()
    assert fila == (None, administradora)
    assert otra_vista.resolver("Por definir") == ResolucionCatalogo("sin_valor")


def test_nombre_ambiguo_y_alias_huerfano_quedan_para_revision(sesion, administradora):
    colegio_id = sesion.scalar(
        text(
            "INSERT INTO crm.unidad_educativa (nombre, localidad) "
            "VALUES ('Colegio Ficticio', 'Localidad A') RETURNING id"
        )
    )
    catalogo = CatalogoImportacion(sesion, "unidad_educativa")
    catalogo.confirmar_alias("Colegio de Prueba", colegio_id, administradora)
    sesion.execute(text("DELETE FROM crm.unidad_educativa WHERE id = :id"), {"id": colegio_id})
    sesion.execute(
        text(
            "INSERT INTO crm.unidad_educativa (nombre, localidad) "
            "VALUES ('Escuela Ficticia', 'Localidad A'), ('Escuela Ficticia', 'Localidad B')"
        )
    )
    catalogo = CatalogoImportacion(sesion, "unidad_educativa")
    assert catalogo.resolver("Colegio de Prueba") == ResolucionCatalogo("desconocida")
    assert catalogo.resolver("Escuela Ficticia") == ResolucionCatalogo("ambigua")
    with pytest.raises(ErrorAlias, match="nombre del catálogo"):
        catalogo.confirmar_alias("Escuela Ficticia", None, administradora)


def test_rechaza_tipo_destino_y_textos_invalidos(sesion, administradora):
    with pytest.raises(ErrorAlias, match="Tipo de catálogo"):
        CatalogoImportacion(sesion, "contacto")

    catalogo = CatalogoImportacion(sesion, "sede")
    with pytest.raises(ErrorAlias, match="destino del alias no existe"):
        catalogo.confirmar_alias("Sede Ficticia", 0, administradora)
    with pytest.raises(ErrorAlias, match="reservado"):
        catalogo.confirmar_alias("Otros", None, administradora)
