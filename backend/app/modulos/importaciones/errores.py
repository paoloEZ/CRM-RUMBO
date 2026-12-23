"""Exportación de las filas que requieren corrección o revisión de teléfono."""

from csv import QUOTE_ALL, writer
from io import StringIO

from sqlalchemy import text
from sqlalchemy.orm import Session


def _celda(valor: object) -> str:
    dato = "" if valor is None else str(valor)
    if dato.lstrip().startswith(("=", "+", "-", "@")) or dato.startswith(("\r", "\n", "\t")):
        return "'" + dato
    return dato


def exportar_errores(sesion: Session, importacion: int, autor: int) -> str | None:
    consulta = {"id": importacion, "autor": autor}
    lote = sesion.execute(
        text(
            "SELECT mapeo_columnas FROM crm.importacion WHERE id = :id AND creado_por = :autor "
            "AND tipo = 'base_contactos' AND estado = 'aplicada'"
        ),
        consulta,
    ).scalar_one_or_none()
    if lote is None:
        return None
    filas = sesion.execute(
        text(
            "SELECT numero_fila, estado_telefono, mensaje_error, datos_originales FROM crm.importacion_fila "
            "WHERE importacion_id = :id AND resultado IN ('error', 'revision') ORDER BY numero_fila"
        ),
        consulta,
    ).all()
    titulos = lote.get("encabezados", [])
    ancho = max([len(titulos), *(len(fila.datos_originales) for fila in filas)])
    buffer = StringIO(newline="")
    csv = writer(buffer, delimiter=";", quoting=QUOTE_ALL)
    csv.writerow(
        [
            "Fila",
            "Estado del teléfono",
            "Motivo",
            *[_celda((titulos[i] if i < len(titulos) else "") or f"Columna {i + 1}") for i in range(ancho)],
        ]
    )
    for fila in filas:
        celdas = [_celda(valor) for valor in fila.datos_originales]
        csv.writerow(
            [fila.numero_fila, fila.estado_telefono, fila.mensaje_error, *celdas, *([""] * (ancho - len(celdas)))]
        )
    sesion.execute(
        text(
            "INSERT INTO crm.auditoria (usuario_id, accion, entidad, entidad_id) "
            "VALUES (:autor, 'importacion.exportar_errores', 'importacion', :id)"
        ),
        {**consulta, "id": str(importacion)},
    )
    return "\ufeff" + buffer.getvalue()
