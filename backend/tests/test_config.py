import pytest
from pydantic import ValidationError

from app.nucleo.config import leer_config

MINIMO = {"DATABASE_URL": "postgresql+psycopg://u:p@db/crm", "SECRETO_SESION": "abc"}


def test_valores_por_defecto():
    config = leer_config(MINIMO)
    assert config.entorno == "desarrollo"
    assert config.zona_horaria == "America/La_Paz"
    assert str(config.zona) == "America/La_Paz"
    assert config.log_formato == "json"
    assert config.gemini_api_key is None


def test_variables_vacias_cuentan_como_no_definidas():
    config = leer_config({**MINIMO, "GEMINI_API_KEY": "", "LOG_FORMATO": ""})
    assert config.gemini_api_key is None
    assert config.log_formato == "json"


def test_faltan_obligatorias():
    with pytest.raises(ValidationError) as error:
        leer_config({})
    campos = {e["loc"][0] for e in error.value.errors()}
    assert {"database_url", "secreto_sesion"} <= campos


def test_los_secretos_no_se_imprimen():
    config = leer_config({**MINIMO, "META_WHATSAPP_TOKEN": "token-muy-secreto"})
    assert "token-muy-secreto" not in repr(config)
    assert "abc" not in str(config.model_dump())
    assert config.meta_whatsapp_token.get_secret_value() == "token-muy-secreto"


def test_zona_horaria_invalida():
    with pytest.raises(ValidationError):
        leer_config({**MINIMO, "ZONA_HORARIA": "America/Atlantida"})


def test_nivel_de_log_sin_importar_mayusculas():
    assert leer_config({**MINIMO, "LOG_NIVEL": "debug"}).log_nivel == "DEBUG"


@pytest.mark.parametrize("secreto", ["corto", "cambiar-secreto-de-sesion-con-mas-de-32-caracteres"])
def test_produccion_exige_un_secreto_real(secreto):
    with pytest.raises(ValidationError):
        leer_config({**MINIMO, "ENTORNO": "produccion", "SECRETO_SESION": secreto})


def test_produccion_con_secreto_valido():
    config = leer_config({**MINIMO, "ENTORNO": "produccion", "SECRETO_SESION": "x" * 40})
    assert config.es_produccion
