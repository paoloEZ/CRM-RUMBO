import { useState, type FormEvent } from "react";

import { api } from "../api/cliente";
import "./importaciones.css";

const CAMPOS = {
  telefono: "Teléfono",
  nombre: "Nombre o apellidos",
  perfil: "Nombre de perfil de WhatsApp",
  correo: "Correo",
  sede: "Sede",
  carrera: "Carrera",
  linea: "Línea",
  unidad_educativa: "Colegio",
  medio_conocimiento: "Medio de conocimiento",
  localidad: "Localidad",
  modalidad: "Modalidad",
  sin_whatsapp: "Sin WhatsApp",
} as const;

const ESTADOS = {
  nueva: "Nueva",
  existente: "Contacto existente",
  duplicada: "Duplicada en el archivo",
  revision_telefono: "Teléfono por revisar",
  error_telefono: "Teléfono inválido o vacío",
  sin_mapeo: "Teléfono sin asociar",
} as const;

const PAISES = {
  BO: "Bolivia",
  BR: "Brasil",
  PE: "Perú",
  AR: "Argentina",
  CL: "Chile",
  PY: "Paraguay",
};

type Campo = keyof typeof CAMPOS;
type Estado = keyof typeof ESTADOS;
type Mapeo = Record<number, Campo>;
type Revision = {
  fila: number;
  tipo: Campo;
  valor: string;
  estado: "ambigua" | "desconocida";
  candidatos: number[] | null;
};
type VistaPrevia = {
  hojas: string[];
  hoja: string | null;
  fila_encabezado: number;
  columnas: { numero: number; nombre: string; campo: Campo | null }[];
  filas_total: number;
  conteo: Partial<Record<Estado, number>>;
  muestra: {
    numero: number;
    nombre: string;
    telefono: { original: string; e164: string | null; motivo: string } | null;
    estado: Estado;
  }[];
  revisiones: Revision[];
  opciones: Partial<Record<Campo, { id: number; nombre: string; contexto: string | null }[]>>;
};

function idRevision(revision: Revision) {
  return `${revision.fila}-${revision.tipo}`;
}

function Revisiones({
  vista,
  decisiones,
  cambiar,
}: {
  vista: VistaPrevia;
  decisiones: Record<string, string>;
  cambiar: (clave: string, valor: string) => void;
}) {
  if (!vista.revisiones.length) return null;
  const pendientes = vista.revisiones.filter((revision) => !decisiones[idRevision(revision)]).length;
  return (
    <section className="importaciones__panel" aria-labelledby="revision-catalogos">
      <h2 className="texto-subtitulo" id="revision-catalogos">Revisión de catálogos</h2>
      <p className="texto-suave" aria-live="polite">
        {pendientes} de {vista.revisiones.length} por revisar. Las decisiones se conservan en esta vista previa.
      </p>
      <div className="importaciones__desplazamiento">
        <table className="importaciones__tabla">
          <thead><tr><th>Fila</th><th>Catálogo</th><th>Valor del archivo</th><th>Coincidencia</th><th>Decisión</th></tr></thead>
          <tbody>
            {vista.revisiones.map((revision) => {
              const { fila, tipo, valor, estado, candidatos } = revision;
              const clave = idRevision(revision);
              const opciones = (vista.opciones[tipo] ?? []).filter((opcion) => !candidatos || candidatos.includes(opcion.id));
              return (
                <tr key={clave}>
                  <td>{fila}</td><td>{CAMPOS[tipo]}</td><td>{valor}</td>
                  <td>{estado === "ambigua" ? "Varias coincidencias" : "Desconocida"}</td>
                  <td>
                    <select
                      className="campo__control"
                      aria-label={`${CAMPOS[tipo]} en la fila ${fila}`}
                      value={decisiones[clave] ?? ""}
                      onChange={(evento) => cambiar(clave, evento.target.value)}
                    >
                      <option value="">Pendiente</option>
                      <option value="sin_valor">Dejar sin valor</option>
                      {opciones.map((opcion) => (
                        <option key={opcion.id} value={opcion.id}>
                          {opcion.nombre}{opcion.contexto ? ` · ${opcion.contexto}` : ""}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Importaciones() {
  const [archivo, setArchivo] = useState<File | null>(null);
  const [pais, setPais] = useState("BO");
  const [vista, setVista] = useState<VistaPrevia | null>(null);
  const [fila, setFila] = useState("");
  const [mapeo, setMapeo] = useState<Partial<Mapeo>>({});
  const [decisiones, setDecisiones] = useState<Record<string, string>>({});
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");

  async function cargar(configuracion: { hoja?: string | null; fila?: string; mapeo?: Partial<Mapeo> } = {}) {
    if (!archivo) return;
    const formato = archivo.name.split(".").pop()?.toLowerCase();
    if (formato !== "csv" && formato !== "xlsx") {
      setError("Selecciona un archivo CSV o Excel (.xlsx).");
      return;
    }
    setCargando(true);
    setError("");
    const consulta = new URLSearchParams({ formato, pais });
    if (configuracion.hoja) consulta.set("hoja", configuracion.hoja);
    if (configuracion.fila) consulta.set("fila_encabezado", configuracion.fila);
    if (configuracion.mapeo) consulta.set("mapeo", JSON.stringify(configuracion.mapeo));
    try {
      const previa = await api.subir<VistaPrevia>(`/importaciones/contactos/vista-previa?${consulta}`, archivo);
      setVista(previa);
      setFila(String(previa.fila_encabezado));
      setMapeo(Object.fromEntries(previa.columnas.map(({ numero, campo }) => [numero, campo ?? undefined])));
      setDecisiones({});
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : "No se pudo obtener la vista previa.");
    } finally {
      setCargando(false);
    }
  }

  function abrir(evento: FormEvent) {
    evento.preventDefault();
    void cargar();
  }

  const mapeoModificado = vista?.columnas.some(({ numero, campo }) => mapeo[numero] !== (campo ?? undefined));
  const filaModificada = vista && fila !== String(vista.fila_encabezado);

  return (
    <div className="importaciones" aria-busy={cargando}>
      <h1 className="texto-titulo">Importación de contactos</h1>
      <form className="importaciones__panel" onSubmit={abrir}>
        <div className="importaciones__controles">
          <label className="campo">
            <span className="campo__etiqueta">Archivo CSV o Excel</span>
            <input
              className="campo__control"
              type="file"
              accept=".csv,.xlsx"
              required
              disabled={cargando}
              onChange={(evento) => {
                setArchivo(evento.target.files?.[0] ?? null);
                setVista(null);
                setError("");
              }}
            />
          </label>
          <label className="campo">
            <span className="campo__etiqueta">País por defecto</span>
            <select className="campo__control" value={pais} disabled={cargando} onChange={(evento) => {
              setPais(evento.target.value);
              setVista(null);
            }}>
              {Object.entries(PAISES).map(([codigo, nombre]) => <option key={codigo} value={codigo}>{nombre}</option>)}
            </select>
          </label>
          <button type="submit" className="boton boton--primario" disabled={!archivo || cargando}>Leer archivo</button>
        </div>
      </form>
      {cargando && <p role="status">Leyendo el archivo…</p>}
      {error && <p className="importaciones__error" role="alert">{error}</p>}

      {vista && (
        <section className="importaciones__panel" aria-labelledby="columnas-t10">
          <h2 className="texto-subtitulo" id="columnas-t10">Encabezados y columnas</h2>
          <div className="importaciones__controles">
            {vista.hojas.length > 0 && (
              <label className="campo">
                <span className="campo__etiqueta">Hoja</span>
                <select className="campo__control" value={vista.hoja ?? ""} disabled={cargando} onChange={(evento) => {
                  void cargar({ hoja: evento.target.value });
                }}>
                  {vista.hojas.map((hoja) => <option key={hoja}>{hoja}</option>)}
                </select>
              </label>
            )}
            <label className="campo">
              <span className="campo__etiqueta">Fila de encabezados</span>
              <input className="campo__control" type="number" min={1} value={fila} disabled={cargando}
                onChange={(evento) => setFila(evento.target.value)} />
            </label>
            <button className="boton" type="button" disabled={cargando || !filaModificada || Number(fila) < 1}
              onClick={() => void cargar({ hoja: vista.hoja, fila })}>Cambiar encabezado</button>
          </div>
          <div className="importaciones__mapeo">
            {vista.columnas.map(({ numero, nombre }) => (
              <label className="campo" key={numero}>
                <span className="campo__etiqueta">{nombre} · Columna {numero}</span>
                <select className="campo__control" value={mapeo[numero] ?? ""} disabled={cargando || !!filaModificada}
                  onChange={(evento) => {
                    const campo = evento.target.value as Campo | "";
                    setMapeo((anterior) => ({ ...anterior, [numero]: campo || undefined }));
                  }}>
                  <option value="">Omitir columna</option>
                  {Object.entries(CAMPOS).map(([clave, etiqueta]) => <option value={clave} key={clave}>{etiqueta}</option>)}
                </select>
              </label>
            ))}
          </div>
          {mapeoModificado && (
            <button className="boton boton--primario" type="button" disabled={cargando || !!filaModificada}
              onClick={() => void cargar({ hoja: vista.hoja, fila, mapeo })}>Actualizar vista previa</button>
          )}
        </section>
      )}

      {vista && !filaModificada && !mapeoModificado && (
        <>
          <Revisiones vista={vista} decisiones={decisiones}
            cambiar={(clave, valor) => setDecisiones((previas) => ({ ...previas, [clave]: valor }))} />
          <section className="importaciones__panel" aria-labelledby="previa-t10">
            <h2 className="texto-subtitulo" id="previa-t10">Vista previa</h2>
            <p className="texto-suave">{vista.filas_total} filas{vista.filas_total > vista.muestra.length ? ` · primeras ${vista.muestra.length} en la tabla` : ""}</p>
            <ul className="importaciones__conteos">
              {Object.entries(ESTADOS).map(([estado, etiqueta]) => {
                const cantidad = vista.conteo[estado as Estado];
                return cantidad ? <li key={estado}><strong>{cantidad}</strong> {etiqueta}</li> : null;
              })}
            </ul>
            <div className="importaciones__desplazamiento">
              <table className="importaciones__tabla">
                <thead><tr><th>Fila</th><th>Nombre</th><th>Teléfono</th><th>Estado</th></tr></thead>
                <tbody>
                  {vista.muestra.map((dato) => (
                    <tr key={dato.numero}>
                      <td>{dato.numero}</td><td>{dato.nombre || "—"}</td>
                      <td>{(dato.telefono?.e164 ?? dato.telefono?.original) || "—"}</td>
                      <td>{ESTADOS[dato.estado]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
