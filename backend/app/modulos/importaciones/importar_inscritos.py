"""Importación transaccional del informe de Plataforma (HU-30 y RN-41/RN-42)."""

from collections import Counter
from datetime import UTC, datetime
from json import dumps

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from app.modulos.catalogos import CatalogoImportacion
from app.nucleo.config import obtener_config
from app.nucleo.telefonos import Pais

from .archivos import ErrorArchivo, Fila, Formato
from .cruce_inscritos import CruceInscrito, cruzar_inscritos, telefono_registrable
from .inscritos import Captacion, InscritoLeido, LecturaInscritos, leer_inscritos
from .persistir_inscritos import (
    aplicar_vinculo,
    buscar_inscrito,
    contactos_para_cruce,
    guardar_inscrito,
    resolver_vinculo,
)
from .vista_previa import firma_encabezado

_CATALOGOS = {
    "sede": "sede",
    "carrera": "carrera",
    "colegio": "unidad_educativa",
    "medio_conocimiento": "medio_conocimiento",
}


def _guardar_lote(
    sesion: Session,
    lectura: LecturaInscritos,
    archivo: str,
    periodo: int,
    sede: int | None,
    pais: Pais,
    autor: int,
) -> int:
    mapeo = {"campos": lectura.mapeo, "firma": firma_encabezado(lectura.encabezado)}
    return sesion.execute(
        text(
            """
            INSERT INTO crm.importacion (tipo, nombre_archivo, periodo_id, sede_id, pais_por_defecto, hoja,
                                         fila_encabezado, columna_inicio, mapeo_columnas, creado_por)
            VALUES ('inscritos', :archivo, :periodo, :sede, :pais, :hoja, :encabezado, :columna,
                    CAST(:mapeo AS jsonb), :autor)
            RETURNING id
            """
        ),
        {
            "archivo": archivo,
            "periodo": periodo,
            "sede": sede,
            "pais": pais,
            "hoja": lectura.hoja,
            "autor": autor,
            "encabezado": lectura.encabezado.numero,
            "columna": mapeo["firma"][0][0],
            "mapeo": dumps(mapeo),
        },
    ).scalar_one()


def _datos_inscrito(
    inscrito: InscritoLeido,
    previo: RowMapping | None,
    cruce: CruceInscrito,
    catalogos: dict[str, CatalogoImportacion],
    sede_id: int | None,
    periodo_id: int,
    lote: int,
    autor: int,
    momento: datetime,
) -> dict:
    anterior = previo or {}
    valores = {
        "nombre_completo": inscrito.nombre_completo,
        "nombre_normalizado": inscrito.nombre_normalizado,
        "ci": inscrito.ci,
        "telefono_e164": telefono_registrable(inscrito),
        "sexo": inscrito.sexo,
        "localidad": inscrito.localidad,
        "tipo_beca": inscrito.tipo_beca,
    }
    for campo, tipo in _CATALOGOS.items():
        valor = getattr(inscrito, campo)
        valores[f"{tipo}_texto"] = valor
        if valor is not None:
            valores[f"{tipo}_id"] = catalogos[campo].resolver(valor).ref_id
    # Una columna omitida en una reimportación conserva el dato previo de Plataforma.
    valores = {
        campo: valor if valor is not None or campo.endswith("_id") else anterior.get(campo)
        for campo, valor in valores.items()
    }
    for tipo in _CATALOGOS.values():
        valores.setdefault(f"{tipo}_id", anterior.get(f"{tipo}_id"))
    if inscrito.sede is None and sede_id is not None:
        valores["sede_id"] = sede_id
        valores["sede_texto"] = None
    if inscrito.fecha_inscripcion.original is None:
        valores.update(
            fecha_inscripcion=anterior.get("fecha_inscripcion"),
            fecha_inscripcion_original=anterior.get("fecha_inscripcion_original"),
            fecha_dudosa=anterior.get("fecha_dudosa", False),
        )
    else:
        valores.update(
            fecha_inscripcion=inscrito.fecha_inscripcion.valor,
            fecha_inscripcion_original=inscrito.fecha_inscripcion.original,
            fecha_dudosa=inscrito.fecha_inscripcion.dudosa,
        )
    cruzado_antes = anterior.get("contacto_id") is not None
    valores.update(
        fecha_nacimiento=(
            anterior.get("fecha_nacimiento")
            if inscrito.fecha_nacimiento.original is None
            else inscrito.fecha_nacimiento.valor
        ),
        periodo_id=periodo_id,
        importacion_id=lote,
        contacto_id=cruce.contacto_id,
        estado_cruce=cruce.estado,
        metodo_cruce=cruce.metodo,
        cruzado_en=anterior.get("cruzado_en") if cruzado_antes else momento if cruce.contacto_id else None,
        cruzado_por=anterior.get("cruzado_por") if cruzado_antes else autor if cruce.contacto_id else None,
    )
    return valores


def _datos_fila(
    lote: int,
    original: Fila,
    resultado: str,
    estado_tel: str | None = None,
    contacto: int | None = None,
    motivo: str | None = None,
) -> dict:
    return {
        "lote": lote,
        "fila": original.numero,
        "original": dumps(original.celdas, default=str),
        "resultado": resultado,
        "estado_tel": estado_tel,
        "motivo": motivo,
        "contacto": contacto,
    }


def _guardar_resultados(sesion: Session, lote: int, autor: int, filas: list[dict], resumen: dict) -> None:
    sesion.execute(
        text(
            """
            INSERT INTO crm.importacion_fila (importacion_id, numero_fila, datos_originales, resultado,
                                              estado_telefono, mensaje_error, contacto_id)
            VALUES (:lote, :fila, CAST(:original AS jsonb), :resultado, :estado_tel, :motivo, :contacto)
            """
        ),
        filas,
    )
    sesion.execute(
        text(
            """
            UPDATE crm.importacion SET estado = 'aplicada', aplicada_en = now(), filas_total = :filas_total,
                filas_nuevas = :nuevos, filas_actualizadas = :actualizados, filas_error = :errores WHERE id = :id
            """
        ),
        resumen,
    )
    sesion.execute(
        text(
            "INSERT INTO crm.auditoria (usuario_id, accion, entidad, entidad_id, detalle) "
            "VALUES (:autor, 'importacion.aplicar', 'importacion', :id, CAST(:detalle AS jsonb))"
        ),
        {"autor": autor, "id": str(lote), "detalle": dumps(resumen)},
    )


def importar_inscritos(
    sesion: Session,
    datos: bytes,
    *,
    formato: Formato,
    archivo: str,
    periodo_id: int,
    sede_id: int | None,
    pais: Pais,
    autor: int,
    hoja: str | None = None,
    fila_encabezado: int | None = None,
) -> dict:
    periodo = sesion.execute(
        text("SELECT captacion_desde, captacion_hasta FROM crm.periodo WHERE id = :id"),
        {"id": periodo_id},
    ).one_or_none()
    if periodo is None:
        raise ErrorArchivo("Selecciona un periodo existente.")
    if sede_id is not None and sesion.scalar(text("SELECT id FROM crm.sede WHERE id = :id"), {"id": sede_id}) is None:
        raise ErrorArchivo("Selecciona una sede existente.")

    momento = datetime.now(UTC)
    captacion = Captacion(*periodo, momento.astimezone(obtener_config().zona).date())
    lectura = leer_inscritos(
        datos,
        formato,
        captacion=captacion,
        pais=pais,
        hoja=hoja,
        fila_encabezado=fila_encabezado,
    )
    if lectura.encabezado.numero > 32767:
        raise ErrorArchivo("La fila de encabezados supera el rango admitido.")
    if not lectura.inscritos and not lectura.filas_sin_nombre:
        raise ErrorArchivo("No hay filas para importar después del encabezado.")

    sesion.execute(text("SELECT pg_advisory_xact_lock(hashtext('crm.importacion.inscritos'))"))
    lote = _guardar_lote(sesion, lectura, archivo, periodo_id, sede_id, pais, autor)
    catalogos = {campo: CatalogoImportacion(sesion, tipo) for campo, tipo in _CATALOGOS.items()}
    propuestas = cruzar_inscritos(lectura.inscritos, contactos_para_cruce(sesion, lectura.inscritos))
    filas = [
        _datos_fila(lote, original, "error", motivo="Falta el nombre del inscrito.")
        for original in lectura.filas_sin_nombre
    ]
    detalle = [
        {"fila": original.numero, "nombre": "", "estado": "error", "motivos": ["Falta el nombre del inscrito."]}
        for original in lectura.filas_sin_nombre
    ]
    resultados = Counter()
    por_metodo = Counter()
    estados = Counter()
    procesados = set()
    fechas_dudosas = 0
    leads_inscritos = 0
    for inscrito, propuesta in zip(lectura.inscritos, propuestas, strict=True):
        previo = buscar_inscrito(sesion, inscrito, periodo_id)
        if previo is not None and previo["id"] in procesados:
            filas.append(_datos_fila(lote, inscrito.fila, "duplicado_en_archivo", inscrito.telefono.estado))
            resultados["duplicado_en_archivo"] += 1
            continue

        vinculo = resolver_vinculo(sesion, inscrito, propuesta, previo, periodo_id)
        cruce = vinculo.cruce
        contacto_auditado = cruce.contacto_id
        if vinculo.preservar_previo:
            id_inscrito, resultado = previo["id"], "sin_cambios"
            contacto_auditado = previo["contacto_id"]
        else:
            valores = _datos_inscrito(inscrito, previo, cruce, catalogos, sede_id, periodo_id, lote, autor, momento)
            id_inscrito, resultado = guardar_inscrito(sesion, valores, previo)
            leads_inscritos += aplicar_vinculo(
                sesion,
                id_inscrito,
                inscrito,
                cruce,
                valores["unidad_educativa_id"],
                vinculo.lead_id,
                autor,
                momento,
            )
        procesados.add(id_inscrito)
        motivos = [vinculo.aviso] if vinculo.aviso else []
        fechas = (("inscripción", inscrito.fecha_inscripcion), ("nacimiento", inscrito.fecha_nacimiento))
        advertencias = [f"Fecha de {nombre} dudosa: {fecha.original}" for nombre, fecha in fechas if fecha.dudosa]
        motivos.extend(advertencias)
        fechas_dudosas += bool(advertencias)
        if cruce.estado == "sin_coincidencia" and inscrito.telefono.estado == "probable":
            motivos.append("Teléfono probable. No se usó para el cruce automático.")
        if motivos or cruce.estado in {"revision", "sin_coincidencia"}:
            detalle.append(
                {
                    "fila": inscrito.fila.numero,
                    "nombre": inscrito.nombre_completo,
                    "estado": cruce.estado,
                    "motivos": motivos,
                }
            )
        filas.append(
            _datos_fila(
                lote,
                inscrito.fila,
                "revision" if cruce.estado == "revision" else resultado,
                inscrito.telefono.estado,
                contacto_auditado,
                " · ".join(motivos) or None,
            )
        )
        resultados[resultado] += 1
        estados[cruce.estado] += 1
        if cruce.estado == "automatico" and cruce.metodo is not None:
            por_metodo[cruce.metodo] += 1

    resumen = {
        "id": lote,
        "filas_total": len(filas),
        "nuevos": resultados["nuevo"],
        "actualizados": resultados["actualizado"],
        "sin_cambios": resultados["sin_cambios"],
        "duplicados": resultados["duplicado_en_archivo"],
        "errores": len(lectura.filas_sin_nombre),
        "automaticos": estados["automatico"],
        "manuales": estados["manual"],
        "revision": estados["revision"],
        "sin_coincidencia": estados["sin_coincidencia"],
        "leads_inscritos": leads_inscritos,
        "fechas_dudosas": fechas_dudosas,
        "por_metodo": dict(por_metodo),
    }
    _guardar_resultados(sesion, lote, autor, filas, resumen)
    return {**resumen, "detalle": sorted(detalle, key=lambda fila: fila["fila"])}
