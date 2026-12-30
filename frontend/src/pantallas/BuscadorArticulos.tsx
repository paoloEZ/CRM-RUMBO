import { useEffect, useState } from "react";

import { buscarArticulos, catalogosArticulos, TIPOS_ARTICULO, type Articulo, type CatalogosArticulos } from "../api/articulos";
import { Enlace } from "../app/rutas";
import { formatoFecha } from "./datosBandeja";

type Resultado =
  | { estado: "cargando" }
  | { estado: "error"; mensaje: string }
  | { estado: "listo"; articulos: Articulo[]; hay_mas: boolean };

export function BuscadorArticulos({ elegir }: { elegir?: (articulo: Articulo) => void }) {
  const [palabra, setPalabra] = useState("");
  const [sede, setSede] = useState("");
  const [carrera, setCarrera] = useState("");
  const [pagina, setPagina] = useState(1);
  const [catalogos, setCatalogos] = useState<CatalogosArticulos>({ sedes: [], carreras: [] });
  const [errorCatalogos, setErrorCatalogos] = useState(false);
  const [resultado, setResultado] = useState<Resultado>({ estado: "cargando" });
  const gestion = !elegir;

  useEffect(() => {
    const solicitud = new AbortController();
    catalogosArticulos(solicitud.signal).then(setCatalogos).catch(() => {
      if (!solicitud.signal.aborted) setErrorCatalogos(true);
    });
    return () => solicitud.abort();
  }, []);

  useEffect(() => {
    const solicitud = new AbortController();
    setResultado({ estado: "cargando" });
    const espera = window.setTimeout(() => {
      buscarArticulos(palabra, sede, carrera, gestion, pagina, solicitud.signal)
        .then((datos) => setResultado({ estado: "listo", ...datos }))
        .catch((error: unknown) => {
          if (!solicitud.signal.aborted) {
            setResultado({ estado: "error", mensaje: error instanceof Error ? error.message : "No se pudo buscar." });
          }
        });
    }, 180);
    return () => {
      window.clearTimeout(espera);
      solicitud.abort();
    };
  }, [palabra, sede, carrera, gestion, pagina]);

  return (
    <div className="articulos__buscador">
      <div className="articulos__filtros">
        <label className="campo">Buscar por palabra o atajo
          <input className="campo__control" type="search" value={palabra} maxLength={160} autoFocus={!!elegir}
            onChange={(e) => { setPalabra(e.target.value); setPagina(1); }}
            onKeyDown={(e) => {
              if (!elegir || e.key !== "Enter") return;
              e.preventDefault();
              if (resultado.estado === "listo" && resultado.articulos.length === 1) elegir(resultado.articulos[0]);
            }} />
        </label>
        <label className="campo">Sede
          <select className="campo__control" value={sede} onChange={(e) => { setSede(e.target.value); setPagina(1); }}>
            <option value="">Todas</option>
            {catalogos.sedes.map((opcion) => <option key={opcion.id} value={opcion.id}>{opcion.nombre}</option>)}
          </select>
        </label>
        <label className="campo">Carrera
          <select className="campo__control" value={carrera}
            onChange={(e) => { setCarrera(e.target.value); setPagina(1); }}>
            <option value="">Todas</option>
            {catalogos.carreras.map((opcion) => <option key={opcion.id} value={opcion.id}>{opcion.nombre}</option>)}
          </select>
        </label>
      </div>
      {errorCatalogos && <p role="alert" className="aviso">No se pudieron cargar los filtros de sede y carrera.</p>}
      {resultado.estado === "cargando" && <p role="status">Buscando artículos…</p>}
      {resultado.estado === "error" && <p role="alert" className="aviso aviso--critico">{resultado.mensaje}</p>}
      {resultado.estado === "listo" && (
        <>
          {resultado.articulos.length === 0 && <p role="status">No se encontraron artículos.</p>}
          <ul className="articulos__resultados">
            {resultado.articulos.map((articulo) => (
              <li key={articulo.id}>
                <div>
                  <strong>{articulo.titulo}</strong>
                  {articulo.atajo && <code> /{articulo.atajo}</code>}
                  <p className="texto-pequeno texto-suave">
                    {TIPOS_ARTICULO[articulo.tipo]} · {articulo.estado === "borrador" ? "Borrador"
                      : articulo.vigente ? "Vigente" : articulo.estado === "archivado" ? "Archivado" : "Fuera de vigencia"}
                    {articulo.vigente_hasta && ` · Hasta ${formatoFecha.format(new Date(articulo.vigente_hasta))}`}
                  </p>
                  {elegir && <p className="articulos__extracto">{articulo.contenido}</p>}
                </div>
                {elegir
                  ? <button className="boton" type="button" onClick={() => elegir(articulo)}>Insertar</button>
                  : <Enlace className="boton" a={`/repositorio/${articulo.id}`}>
                    {articulo.editable ? "Abrir editor" : "Ver artículo"}
                  </Enlace>}
              </li>
            ))}
          </ul>
          {(pagina > 1 || resultado.hay_mas) && (
            <div className="articulos__acciones">
              <button type="button" className="boton" disabled={pagina === 1} onClick={() => setPagina(pagina - 1)}>
                Anterior
              </button>
              <span>Página {pagina}</span>
              <button type="button" className="boton" disabled={!resultado.hay_mas} onClick={() => setPagina(pagina + 1)}>
                Siguiente
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
