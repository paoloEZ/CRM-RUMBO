"""Lectura y consolidación de la jornada en el formato RN-82."""

from collections import Counter
from datetime import date

from sqlalchemy import Connection, text

METRICAS = {
    "messenger_recibidos": "Messenger recibidos",
    "whatsapp_recibidos": "WhatsApp recibidos",
    "comentarios_recibidos": "Comentarios recibidos",
    "tiktok_recibidos": "TikTok recibidos",
    "otros_recibidos": "Otros recibidos",
    "total_recibidos": "Total recibidos",
    "respuestas_a_entrantes": "Respuestas a entrantes",
    "seguimientos_enviados": "Seguimientos enviados",
    "contactos_a_base_de_datos": "Contactos a base de datos",
    "mensajes_de_campania": "Mensajes de campaña",
    "recuperacion_de_interesados": "Recuperación de interesados",
    "otros_enviados": "Otros enviados",
    "total_enviados": "Total enviados",
    "conversaciones_respondidas": "Conversaciones respondidas",
    "conversaciones_pendientes": "Conversaciones pendientes",
    "interesados_nuevos": "Interesados nuevos",
    "interesados_en_seguimiento": "Interesados en seguimiento",
    "interesados_con_intencion": "Interesados con intención de inscripción",
    "derivados_a_asesor": "Derivados a asesor",
    "inscripciones_verificadas": "Inscripciones verificadas",
}
COLUMNAS_DIARIO = {
    "fecha": "Fecha",
    "funcionario": "Funcionario",
    "sede": "Sede",
    "hora_inicio": "Hora inicio",
    "hora_fin": "Hora fin",
    **METRICAS,
    "observaciones": "Observaciones / incidencias",
}
INDICADORES = {
    "respuesta": "Porcentaje de respuesta",
    "cumplimiento": "Cumplimiento de seguimiento",
    "interesados_nuevos": "Interesados nuevos",
    "conversion": "Conversión a inscripción",
    "pendientes_al_cierre": "Pendientes al cierre",
}
PORCENTAJES = {"respuesta", "cumplimiento", "conversion"}
COLUMNAS_PENDIENTES = {
    "conversacion_id": "Conversación",
    "funcionario": "Responsable",
    "sede": "Sede",
    "antiguedad_horas": "Antigüedad (horas)",
}


def _acumular(totales: dict[str, int], fila: dict) -> None:
    for metrica in METRICAS:
        totales[metrica] += fila[metrica]


def _porcentaje(numerador: int, denominador: int) -> float | None:
    return numerador / denominador if denominador else None


def consultar(conexion: Connection, desde: date, hasta: date) -> dict:
    parametros = {"desde": desde, "hasta": hasta}
    filas = [
        dict(fila)
        for fila in conexion.execute(
            text(
                "SELECT * FROM crm.rpt_jornada_detalle WHERE fecha BETWEEN :desde AND :hasta "
                "ORDER BY fecha, funcionario, sede, funcionario_id"
            ),
            parametros,
        ).mappings()
    ]
    totales = dict.fromkeys(METRICAS, 0)
    por_funcionario: dict[int | str, dict] = {}
    por_sede: dict[str, dict[str, int]] = {}
    for fila in filas:
        funcionario_id = fila.pop("funcionario_id")
        nombre = fila["funcionario"]
        clave = funcionario_id if funcionario_id is not None else nombre
        _acumular(totales, fila)
        _acumular(por_funcionario.setdefault(clave, {"funcionario": nombre, **dict.fromkeys(METRICAS, 0)}), fila)
        _acumular(por_sede.setdefault(fila["sede"], dict.fromkeys(METRICAS, 0)), fila)
    nombres = Counter(fila["funcionario"] for fila in por_funcionario.values())
    for clave, fila in por_funcionario.items():
        nombre = fila["funcionario"]
        if isinstance(clave, int) and nombres[nombre] > 1:
            fila["funcionario"] = f"{nombre} (ID {clave})"

    programados, cumplidos = conexion.execute(
        text(
            "SELECT count(*), count(*) FILTER (WHERE cumplido) FROM crm.rpt_seguimiento_programado "
            "WHERE fecha_programada BETWEEN :desde AND :hasta"
        ),
        parametros,
    ).one()
    pendientes = [
        dict(fila)
        for fila in conexion.execute(
            text(
                "SELECT conversacion_id, funcionario, sede, antiguedad_segundos / 3600.0::float8 AS antiguedad_horas "
                "FROM crm.rpt_jornada_pendiente WHERE fecha = :hasta "
                "ORDER BY antiguedad_segundos DESC, conversacion_id"
            ),
            {"hasta": hasta},
        ).mappings()
    ]
    respondidas = totales["conversaciones_respondidas"]
    interesados = totales["interesados_nuevos"]
    indicadores = {
        "respuesta": _porcentaje(respondidas, respondidas + totales["conversaciones_pendientes"]),
        "cumplimiento": _porcentaje(cumplidos, programados),
        "interesados_nuevos": interesados,
        "conversion": _porcentaje(totales["inscripciones_verificadas"], interesados),
        "pendientes_al_cierre": len(pendientes),
    }
    return {
        "desde": desde,
        "hasta": hasta,
        "columnas": {"diario": COLUMNAS_DIARIO, "metricas": METRICAS, "pendientes": COLUMNAS_PENDIENTES},
        "diario": filas,
        "consolidado": {
            "total": totales,
            "por_funcionario": sorted(por_funcionario.values(), key=lambda fila: fila["funcionario"]),
            "por_sede": [{"sede": nombre, **por_sede[nombre]} for nombre in sorted(por_sede)],
        },
        "indicadores": [
            {"nombre": titulo, "valor": indicadores[clave], "porcentaje": clave in PORCENTAJES}
            for clave, titulo in INDICADORES.items()
        ],
        "pendientes": pendientes,
    }
