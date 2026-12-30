"""Publicación, búsqueda e inserción de artículos en P02 y P07."""

from datetime import datetime
from typing import Annotated, Literal, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.nucleo.autenticacion import UsuarioActual, requiere_rol
from app.nucleo.bd import obtener_sesion

router = APIRouter(prefix="/repositorio", tags=["repositorio"])
Lector = Annotated[UsuarioActual, Depends(requiere_rol("operador", "administradora", "admin_tecnico"))]
Editor = Annotated[UsuarioActual, Depends(requiere_rol("operador", "administradora"))]
Publicador = Annotated[UsuarioActual, Depends(requiere_rol("administradora"))]
Sesion = Annotated[Session, Depends(obtener_sesion)]
Id = Annotated[int, Path(gt=0, le=2**63 - 1)]
Version = Annotated[int, Field(gt=0, le=2**63 - 1)]
TipoArticulo = Literal["ficha_carrera", "promocion", "sede", "guion", "procedimiento"]
_VIGENTE = """
    a.estado = 'publicado' AND a.vigente_desde <= statement_timestamp()
    AND (a.vigente_hasta IS NULL OR a.vigente_hasta > statement_timestamp())
"""
_GESTION = "(a.estado = 'borrador' AND a.responsable_id = :usuario) OR :administradora"
_CAMPOS = f"""
    a.id, a.tipo, a.titulo, a.atajo, a.estado, a.sede_id, a.carrera_id,
    a.vigente_desde, a.vigente_hasta, a.version_actual_id AS version_id, v.contenido,
    ({_VIGENTE}) AS vigente, ({_GESTION}) AS editable
"""
_TAMANO_PAGINA = 30


class DatosArticulo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo: TipoArticulo
    titulo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    contenido: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]
    atajo: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[a-z0-9_-]{2,40}$")] | None = None
    carrera_id: Annotated[int, Field(gt=0, le=2**31 - 1)] | None = None
    sede_id: Annotated[int, Field(gt=0, le=32767)] | None = None
    vigente_desde: AwareDatetime
    vigente_hasta: AwareDatetime | None = None


class EditarArticulo(DatosArticulo):
    version_id: Version


class SolicitudPublicacion(BaseModel):
    version_id: Version


class Articulo(BaseModel):
    id: int
    tipo: TipoArticulo
    titulo: str
    contenido: str
    atajo: str | None
    carrera_id: int | None
    sede_id: int | None
    vigente_desde: datetime
    vigente_hasta: datetime | None
    estado: Literal["borrador", "publicado", "archivado"]
    version_id: int
    vigente: bool
    editable: bool


class PaginaArticulos(BaseModel):
    articulos: list[Articulo]
    hay_mas: bool


def _permisos(usuario: UsuarioActual) -> dict:
    return {"usuario": usuario.id, "administradora": usuario.rol == "administradora"}


@router.get("/articulos")
def buscar_articulos(
    usuario: Lector,
    sesion: Sesion,
    respuesta: Response,
    palabra: Annotated[str, Query(max_length=160)] = "",
    sede_id: Annotated[int | None, Query(gt=0, le=32767)] = None,
    carrera_id: Annotated[int | None, Query(gt=0, le=2**31 - 1)] = None,
    gestion: bool = False,
    pagina: Annotated[int, Query(ge=1, le=10000)] = 1,
) -> PaginaArticulos:
    filas = (
        sesion.execute(
            text(
                f"""
            SELECT {_CAMPOS}
            FROM articulo a JOIN articulo_version v ON v.id = a.version_actual_id AND v.articulo_id = a.id
            WHERE (({_VIGENTE}) OR (:gestion AND ({_GESTION})))
              AND (CAST(:sede AS smallint) IS NULL OR a.sede_id = :sede)
              AND (CAST(:carrera AS integer) IS NULL OR a.carrera_id = :carrera)
              AND (:palabra = '' OR strpos(lower(concat_ws(' ', a.titulo, a.atajo, v.contenido)), lower(:palabra)) > 0)
            ORDER BY (a.atajo = lower(:palabra)) DESC NULLS LAST, a.titulo, a.id
            LIMIT :limite OFFSET :salto
            """
            ),
            {
                **_permisos(usuario),
                "palabra": palabra.strip(),
                "sede": sede_id,
                "carrera": carrera_id,
                "gestion": gestion,
                "limite": _TAMANO_PAGINA + 1,
                "salto": (pagina - 1) * _TAMANO_PAGINA,
            },
        )
        .mappings()
        .all()
    )
    respuesta.headers["Cache-Control"] = "no-store"
    return PaginaArticulos(
        articulos=[Articulo.model_validate(fila) for fila in filas[:_TAMANO_PAGINA]],
        hay_mas=len(filas) > _TAMANO_PAGINA and pagina < 10000,
    )


@router.get("/catalogos")
def catalogos(_: Lector, sesion: Sesion, respuesta: Response) -> dict:
    respuesta.headers["Cache-Control"] = "no-store"
    opciones = {}
    for clave, tabla in (("sedes", "sede"), ("carreras", "carrera")):
        filas = sesion.execute(text(f"SELECT id, nombre FROM {tabla} ORDER BY nombre, id")).mappings()
        opciones[clave] = [dict(fila) for fila in filas]
    return opciones


@router.get("/articulos/{articulo_id}")
def consultar_articulo(articulo_id: Id, usuario: Lector, sesion: Sesion, respuesta: Response) -> Articulo:
    fila = (
        sesion.execute(
            text(
                f"""
            SELECT {_CAMPOS}
            FROM articulo a JOIN articulo_version v ON v.id = a.version_actual_id AND v.articulo_id = a.id
            WHERE a.id = :id AND (({_VIGENTE}) OR ({_GESTION}))
            """
            ),
            {**_permisos(usuario), "id": articulo_id},
        )
        .mappings()
        .one_or_none()
    )
    if fila is None:
        raise HTTPException(404, "Artículo no disponible.")
    respuesta.headers["Cache-Control"] = "no-store"
    return Articulo.model_validate(fila)


def _validar(datos: DatosArticulo) -> dict:
    if datos.tipo == "promocion" and datos.vigente_hasta is None:
        raise HTTPException(422, "Una promoción requiere fecha de fin de vigencia.")
    if datos.vigente_hasta is not None and datos.vigente_hasta <= datos.vigente_desde:
        raise HTTPException(422, "El fin de la vigencia debe ser posterior a su inicio.")
    return datos.model_dump(exclude={"version_id"})


def _bloquear(sesion: Session, articulo_id: int, usuario: UsuarioActual, version_id: int) -> None:
    fila = (
        sesion.execute(
            text(
                f"""
            SELECT a.version_actual_id, ({_GESTION}) AS editable
            FROM articulo a WHERE a.id = :id FOR UPDATE
            """
            ),
            {**_permisos(usuario), "id": articulo_id},
        )
        .mappings()
        .one_or_none()
    )
    if fila is None or not fila["editable"]:
        raise HTTPException(404, "Artículo no disponible para edición.")
    if fila["version_actual_id"] != version_id:
        raise HTTPException(409, "El artículo cambió. Vuelve a abrirlo antes de guardar.")


def _guardar_version(sesion: Session, articulo_id: int, contenido: str, usuario_id: int) -> None:
    # Los mensajes conservan la referencia al contenido exacto que se envió.
    sesion.execute(
        text(
            """
            WITH version AS (
                INSERT INTO articulo_version (articulo_id, numero, contenido, creado_por)
                SELECT :id, coalesce(max(numero), 0) + 1, :contenido, :usuario
                FROM articulo_version WHERE articulo_id = :id
                RETURNING id
            )
            UPDATE articulo SET version_actual_id = (SELECT id FROM version) WHERE id = :id
            """
        ),
        {"id": articulo_id, "contenido": contenido, "usuario": usuario_id},
    )


def _traducir_integridad(sesion: Session, error: IntegrityError) -> NoReturn:
    sesion.rollback()
    if getattr(getattr(error.orig, "diag", None), "constraint_name", None) == "ux_articulo_atajo_publicado":
        raise HTTPException(409, "Ese atajo ya está en uso en un artículo publicado.") from None
    if getattr(error.orig, "sqlstate", None) == "23503":
        raise HTTPException(422, "La sede o la carrera seleccionada no existe.") from None
    raise error


@router.post("/articulos", status_code=201)
def crear_articulo(datos: DatosArticulo, usuario: Editor, sesion: Sesion, respuesta: Response) -> Articulo:
    campos = _validar(datos)
    try:
        articulo_id = sesion.execute(
            text(
                """
                INSERT INTO articulo (tipo, titulo, atajo, carrera_id, sede_id, vigente_desde,
                                      vigente_hasta, responsable_id)
                VALUES (:tipo, :titulo, :atajo, :carrera_id, :sede_id, :vigente_desde, :vigente_hasta, :usuario)
                RETURNING id
                """
            ),
            {**campos, "usuario": usuario.id},
        ).scalar_one()
        _guardar_version(sesion, articulo_id, datos.contenido, usuario.id)
        articulo = consultar_articulo(articulo_id, usuario, sesion, respuesta)
        sesion.commit()
        return articulo
    except IntegrityError as error:
        _traducir_integridad(sesion, error)


@router.patch("/articulos/{articulo_id}")
def editar_articulo(
    articulo_id: Id, datos: EditarArticulo, usuario: Editor, sesion: Sesion, respuesta: Response
) -> Articulo:
    _bloquear(sesion, articulo_id, usuario, datos.version_id)
    campos = _validar(datos)
    try:
        sesion.execute(
            text(
                """
                UPDATE articulo SET tipo = :tipo, titulo = :titulo, atajo = :atajo, carrera_id = :carrera_id,
                    sede_id = :sede_id, vigente_desde = :vigente_desde, vigente_hasta = :vigente_hasta
                WHERE id = :id
                """
            ),
            {**campos, "id": articulo_id},
        )
        _guardar_version(sesion, articulo_id, datos.contenido, usuario.id)
        articulo = consultar_articulo(articulo_id, usuario, sesion, respuesta)
        sesion.commit()
        return articulo
    except IntegrityError as error:
        _traducir_integridad(sesion, error)


@router.post("/articulos/{articulo_id}/publicar")
def publicar_articulo(
    articulo_id: Id, datos: SolicitudPublicacion, usuario: Publicador, sesion: Sesion, respuesta: Response
) -> Articulo:
    _bloquear(sesion, articulo_id, usuario, datos.version_id)
    try:
        sesion.execute(
            text("UPDATE articulo SET estado = 'publicado' WHERE id = :id AND estado <> 'publicado'"),
            {"id": articulo_id},
        )
        articulo = consultar_articulo(articulo_id, usuario, sesion, respuesta)
        sesion.commit()
        return articulo
    except IntegrityError as error:
        _traducir_integridad(sesion, error)


def articulo_enviado(sesion: Session, version_id: int, mensaje: str) -> TipoArticulo:
    fila = sesion.execute(
        text(
            f"""
            SELECT a.tipo, v.contenido
            FROM articulo a JOIN articulo_version v ON v.id = a.version_actual_id AND v.articulo_id = a.id
            WHERE v.id = :version AND ({_VIGENTE})
            FOR SHARE OF a
            """
        ),
        {"version": version_id},
    ).one_or_none()
    if fila is None:
        raise HTTPException(409, "El artículo cambió o ya no está vigente. Vuelve a seleccionarlo.")
    if fila.contenido.replace("\r\n", "\n").replace("\r", "\n") not in mensaje:
        raise HTTPException(422, "El mensaje debe conservar el contenido del artículo seleccionado.")
    return fila.tipo
