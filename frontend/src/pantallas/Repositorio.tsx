import { useEffect, useState, type FormEvent } from "react";

import { api } from "../api/cliente";
import {
  catalogosArticulos, RUTA_ARTICULOS, TIPOS_ARTICULO, type Articulo, type CatalogosArticulos, type DatosArticulo,
} from "../api/articulos";
import { Enlace, useRutas } from "../app/rutas";
import { useSesion } from "../app/sesion";
import { BuscadorArticulos } from "./BuscadorArticulos";
import { formatoFecha } from "./datosBandeja";
import "./repositorio.css";

const fechaBolivia = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "America/La_Paz", year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});

function formulario(inicial?: DatosArticulo): DatosArticulo {
  return {
    tipo: inicial?.tipo ?? "ficha_carrera",
    titulo: inicial?.titulo ?? "",
    contenido: inicial?.contenido ?? "",
    atajo: inicial?.atajo ?? null,
    carrera_id: inicial?.carrera_id ?? null,
    sede_id: inicial?.sede_id ?? null,
    vigente_desde: fechaBolivia.format(inicial ? new Date(inicial.vigente_desde) : new Date()).replace(" ", "T"),
    vigente_hasta: inicial?.vigente_hasta
      ? fechaBolivia.format(new Date(inicial.vigente_hasta)).replace(" ", "T") : null,
  };
}

function EditorArticulo({ id, puedePublicar }: { id: string | null; puedePublicar: boolean }) {
  const { navegar } = useRutas();
  const [articulo, setArticulo] = useState<Articulo | null>(null);
  const [datos, setDatos] = useState<DatosArticulo>(() => formulario());
  const [catalogos, setCatalogos] = useState<CatalogosArticulos>({ sedes: [], carreras: [] });
  const [cargando, setCargando] = useState(true);
  const [errorCarga, setErrorCarga] = useState<string | null>(null);
  const [errorGuardar, setErrorGuardar] = useState<string | null>(null);
  const [estado, setEstado] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [cambios, setCambios] = useState(false);

  useEffect(() => {
    const solicitud = new AbortController();
    Promise.all([
      catalogosArticulos(solicitud.signal),
      id ? api.get<Articulo>(`${RUTA_ARTICULOS}/${id}`, solicitud.signal) : Promise.resolve(null),
    ]).then(([opciones, encontrado]) => {
      if (solicitud.signal.aborted) return;
      setCatalogos(opciones);
      setArticulo(encontrado);
      setDatos(formulario(encontrado ?? undefined));
      setCargando(false);
    }).catch((error: unknown) => {
      if (solicitud.signal.aborted) return;
      setErrorCarga(error instanceof Error ? error.message : "No se pudo abrir el artículo.");
      setCargando(false);
    });
    return () => solicitud.abort();
  }, [id]);

  function cambiar<K extends keyof DatosArticulo>(campo: K, valor: DatosArticulo[K]) {
    setDatos((actual) => ({ ...actual, [campo]: valor }));
    setCambios(true);
    setEstado(null);
  }

  async function guardar(publicar = false) {
    if (guardando) return;
    setGuardando(true);
    setErrorGuardar(null);
    setEstado(null);
    try {
      const cuerpo = {
        ...datos,
        vigente_desde: `${datos.vigente_desde}:00-04:00`,
        vigente_hasta: datos.vigente_hasta ? `${datos.vigente_hasta}:00-04:00` : null,
      };
      const ruta = articulo ? `${RUTA_ARTICULOS}/${articulo.id}` : RUTA_ARTICULOS;
      const resultado = articulo
        ? publicar
          ? await api.post<Articulo>(`${ruta}/publicar`, { version_id: articulo.version_id })
          : await api.patch<Articulo>(ruta, { ...cuerpo, version_id: articulo.version_id })
        : await api.post<Articulo>(ruta, cuerpo);
      setArticulo(resultado);
      setDatos(formulario(resultado));
      setCambios(false);
      setEstado(publicar ? "Artículo publicado." : "Artículo guardado.");
      if (!id) navegar(`/repositorio/${resultado.id}`, { reemplazar: true });
    } catch (error) {
      setErrorGuardar(error instanceof Error ? error.message : "No se pudo guardar el artículo.");
    } finally {
      setGuardando(false);
    }
  }

  function alGuardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    void guardar();
  }

  if (cargando) return <p role="status">Cargando artículo…</p>;
  if (errorCarga) return <p className="aviso aviso--critico" role="alert">{errorCarga}</p>;

  if (articulo && !articulo.editable) {
    return (
      <article className="articulos__editor">
        <h1 className="texto-titulo">{articulo.titulo}</h1>
        <p>{TIPOS_ARTICULO[articulo.tipo]} · {articulo.atajo ? `/${articulo.atajo}` : "Sin atajo"}</p>
        <p>Vigente desde {formatoFecha.format(new Date(articulo.vigente_desde))}
          {articulo.vigente_hasta && ` hasta ${formatoFecha.format(new Date(articulo.vigente_hasta))}`}</p>
        <p className="articulos__contenido">{articulo.contenido}</p>
      </article>
    );
  }

  return (
    <div className="articulos__editor">
      <h1 className="texto-titulo">{articulo ? "Editar artículo" : "Crear borrador"}</h1>
      {articulo && <p className="texto-suave">
        {articulo.estado === "publicado" ? articulo.vigente ? "Publicado y vigente" : "Publicado, fuera de vigencia"
          : articulo.estado === "archivado" ? "Archivado" : "Borrador"}
      </p>}
      {errorGuardar && <p role="alert" className="aviso aviso--critico">{errorGuardar}</p>}
      {estado && <p role="status" className="aviso">{estado}</p>}
      <form onSubmit={alGuardar}>
        <fieldset disabled={guardando}>
          <label className="campo">Título
            <input className="campo__control" required maxLength={160} value={datos.titulo}
              onChange={(e) => cambiar("titulo", e.target.value)} />
          </label>
          <div className="articulos__filtros">
            <label className="campo">Tipo
              <select className="campo__control" value={datos.tipo}
                onChange={(e) => cambiar("tipo", e.target.value as DatosArticulo["tipo"])}>
                {Object.entries(TIPOS_ARTICULO).map(([tipo, nombre]) => <option key={tipo} value={tipo}>{nombre}</option>)}
              </select>
            </label>
            <label className="campo">Sede
              <select className="campo__control" value={datos.sede_id ?? ""}
                onChange={(e) => cambiar("sede_id", Number(e.target.value) || null)}>
                <option value="">Todas</option>
                {catalogos.sedes.map((opcion) => <option key={opcion.id} value={opcion.id}>{opcion.nombre}</option>)}
              </select>
            </label>
            <label className="campo">Carrera
              <select className="campo__control" value={datos.carrera_id ?? ""}
                onChange={(e) => cambiar("carrera_id", Number(e.target.value) || null)}>
                <option value="">Todas</option>
                {catalogos.carreras.map((opcion) => <option key={opcion.id} value={opcion.id}>{opcion.nombre}</option>)}
              </select>
            </label>
          </div>
          <label className="campo">Atajo opcional
            <input className="campo__control" value={datos.atajo ?? ""} pattern="[a-z0-9_\-]{2,40}" maxLength={40}
              placeholder="ficha-enfermeria" onChange={(e) => cambiar("atajo", e.target.value.toLowerCase() || null)} />
          </label>
          <label className="campo">Contenido
            <textarea className="campo__control" rows={7} required maxLength={4096} value={datos.contenido}
              onChange={(e) => cambiar("contenido", e.target.value)} />
          </label>
          <div className="articulos__filtros">
            <label className="campo">Vigente desde (hora de Bolivia)
              <input className="campo__control" type="datetime-local" required value={datos.vigente_desde}
                onChange={(e) => cambiar("vigente_desde", e.target.value)} />
            </label>
            <label className="campo">Vigente hasta (hora de Bolivia)
              <input className="campo__control" type="datetime-local" value={datos.vigente_hasta ?? ""}
                required={datos.tipo === "promocion"} min={datos.vigente_desde}
                onChange={(e) => cambiar("vigente_hasta", e.target.value || null)} />
            </label>
          </div>
          <div className="articulos__acciones">
            <button type="submit" className="boton boton--primario">
              {articulo ? "Guardar cambios" : "Guardar borrador"}
            </button>
            {puedePublicar && articulo && articulo.estado !== "publicado" && (
              <button type="button" className="boton" disabled={cambios} onClick={() => void guardar(true)}>
                Publicar
              </button>
            )}
            {puedePublicar && articulo?.estado === "borrador" && cambios && (
              <span className="texto-pequeno texto-suave">Guarda los cambios antes de publicar.</span>
            )}
          </div>
        </fieldset>
      </form>
    </div>
  );
}

export function Repositorio() {
  const { usuario } = useSesion();
  const { camino } = useRutas();
  const puedeEditar = usuario?.rol === "operador" || usuario?.rol === "administradora";
  const destino = camino.split("/").filter(Boolean)[1];
  if (!destino) {
    return (
      <section className="articulos">
        <header className="articulos__encabezado">
          <h1 className="texto-titulo">Repositorio de artículos</h1>
          {puedeEditar && <Enlace a="/repositorio/nuevo" className="boton boton--primario">Crear borrador</Enlace>}
        </header>
        <BuscadorArticulos />
      </section>
    );
  }
  if ((destino === "nuevo" && !puedeEditar) || (destino !== "nuevo" && !/^\d+$/.test(destino))) {
    return <p className="aviso" role="status">Artículo no disponible.</p>;
  }

  return (
    <section className="articulos">
      <Enlace a="/repositorio">Volver a los artículos</Enlace>
      <EditorArticulo key={destino} id={destino === "nuevo" ? null : destino}
        puedePublicar={usuario?.rol === "administradora"} />
    </section>
  );
}
