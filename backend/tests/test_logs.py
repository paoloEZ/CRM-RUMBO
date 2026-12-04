import json
import logging

from app.nucleo.logs import FormatoJson, FormatoTexto, id_solicitud_actual


def _registro(mensaje="hola", **extra):
    registro = logging.makeLogRecord({"name": "rumbo.prueba", "levelname": "INFO", "levelno": 20, "msg": mensaje})
    for clave, valor in extra.items():
        setattr(registro, clave, valor)
    return registro


def test_json_con_campos_basicos():
    linea = json.loads(FormatoJson().format(_registro()))
    assert linea["nivel"] == "INFO"
    assert linea["origen"] == "rumbo.prueba"
    assert linea["mensaje"] == "hola"
    assert linea["hora"].endswith("+00:00")
    assert "id_solicitud" not in linea


def test_json_incluye_datos_e_id_de_solicitud():
    marca = id_solicitud_actual.set("abc123")
    try:
        linea = json.loads(FormatoJson().format(_registro(datos={"estado": 200, "ruta": "/salud"})))
    finally:
        id_solicitud_actual.reset(marca)
    assert linea["id_solicitud"] == "abc123"
    assert linea["estado"] == 200
    assert linea["ruta"] == "/salud"


def test_json_con_excepcion_y_acentos():
    try:
        raise ValueError("falló la conexión")
    except ValueError:
        import sys

        registro = _registro("algo salió mal", exc_info=sys.exc_info())
    salida = FormatoJson().format(registro)
    linea = json.loads(salida)
    assert "falló la conexión" in linea["excepcion"]
    assert "salió" in salida  # sin escapar los acentos


def test_texto_legible():
    texto = FormatoTexto().format(_registro("solicitud", datos={"estado": 404}))
    assert "solicitud" in texto and "estado=404" in texto
