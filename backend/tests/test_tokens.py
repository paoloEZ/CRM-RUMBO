from datetime import UTC, datetime, timedelta

from app.nucleo.intentos import LimitadorIntentos
from app.nucleo.tokens import crear_token, leer_token

AHORA = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
DOCE_HORAS = timedelta(hours=12)


def test_token_valido():
    token = crear_token(7, "operador", AHORA, DOCE_HORAS, "secreto")
    datos = leer_token(token, "secreto", AHORA + timedelta(hours=1))
    assert datos.usuario_id == 7 and datos.rol == "operador"
    assert datos.vence == AHORA + DOCE_HORAS


def test_token_vencido():
    token = crear_token(7, "operador", AHORA, DOCE_HORAS, "secreto")
    assert leer_token(token, "secreto", AHORA + DOCE_HORAS) is None


def test_token_con_otro_secreto_no_vale():
    token = crear_token(7, "operador", AHORA, DOCE_HORAS, "secreto")
    assert leer_token(token, "otro-secreto", AHORA) is None


def test_token_alterado_no_vale():
    token = crear_token(7, "operador", AHORA, DOCE_HORAS, "secreto")
    falso = crear_token(1, "admin_tecnico", AHORA, DOCE_HORAS, "adivinado")
    # Datos de un token con la firma de otro: no pasa
    assert leer_token(falso.split(".")[0] + "." + token.split(".")[1], "secreto", AHORA) is None


def test_basura_no_rompe():
    for token in (None, "", "sin-punto", "a.b.c", "!!!.???", "e30.firma"):
        assert leer_token(token, "secreto", AHORA) is None


def test_no_lleva_datos_personales():
    import base64
    import json

    cuerpo = crear_token(7, "operador", AHORA, DOCE_HORAS, "secreto").split(".")[0]
    datos = json.loads(base64.urlsafe_b64decode(cuerpo + "=" * (-len(cuerpo) % 4)))
    assert set(datos) == {"u", "r", "e", "v"}


def test_limitador_bloquea_al_quinto_fallo_y_libera_tras_la_ventana():
    limitador = LimitadorIntentos(maximo=5, ventana=timedelta(minutes=15))
    for minuto in range(4):
        limitador.registrar_fallo("Ana@x.bo", AHORA + timedelta(minutes=minuto))
    assert not limitador.bloqueado("ana@x.bo", AHORA + timedelta(minutes=4))
    limitador.registrar_fallo("ana@x.bo", AHORA + timedelta(minutes=4))
    assert limitador.bloqueado("ana@x.bo", AHORA + timedelta(minutes=5))
    assert not limitador.bloqueado("otro@x.bo", AHORA + timedelta(minutes=5))
    # 15 minutos después del primer fallo quedan 4 en la ventana
    assert not limitador.bloqueado("ana@x.bo", AHORA + timedelta(minutes=15))


def test_limitador_se_limpia_al_ingresar():
    limitador = LimitadorIntentos(maximo=2)
    limitador.registrar_fallo("ana@x.bo", AHORA)
    limitador.registrar_fallo("ana@x.bo", AHORA)
    limitador.limpiar("ANA@x.bo")
    assert not limitador.bloqueado("ana@x.bo", AHORA)
