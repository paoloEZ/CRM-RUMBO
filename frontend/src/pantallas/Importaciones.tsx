import { useState, type FormEvent } from "react";

import { api } from "../api/cliente";
import { ConfirmarImportacion, ResumenImportacion, type DatosImportacion, type ResultadoImportacion } from "./ConfirmarImportacion";
import { ImportarInscritos } from "./ImportarInscritos";
import { PAISES } from "./paisesImportacion";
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

type Campo = keyof typeof CAMPOS;
type Estado = keyof typeof ESTADOS;
type Mapeo = Record<number, Campo>;
type Revision = {
  fila: number;
  tipo: Campo;
  valor: string;
  estado: "ambigua" | "desconocida";
  candidatos: number[] | null;
  requiere_telefono: boolean;
};
type TelefonoProbable = { fila: number; original: string; e164: string | null; motivo: string };
type VistaPrevia = {
  huella: string;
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
  telefonos_probables: TelefonoProbable[];
  opciones: Partial<Record<Campo, { id: number; nombre: string; contexto: string | null }[]>>;
};

function idRevision(revision: Revision) {
  return `${revision.fila}-${revision.tipo}`;
}

function codificar(archivo: File): Promise<string> {
  return new Promise((resolver, rechazar) => {
    const lector = new FileReader();
    lector.onerror = () => rechazar(new Error("Vuelve a seleccionar el archivo para confirmar."));
    lector.onload = () => resolver(String(lector.result).split(",")[1]);
    lector.readAsDataURL(archivo);
  });
}

function Revisiones({
  vista,
  activas,
  decisiones,
  cambiar,
  alias,
  guardarAlias,
  ocupada,
}: {
  vista: VistaPrevia;
  activas: Revision[];
  decisiones: Record<string, string>;
  cambiar: (clave: string, valor: string) => void;
  alias: Record<string, boolean>;
  guardarAlias: (clave: string, valor: boolean) => void;
  ocupada: boolean;
}) {
  if (!activas.length) return null;
  const pendientes = activas.filter((revision) => !decisiones[idRevision(revision)]).length;
  return (
    <section className="importaciones__panel" aria-labelledby="revision-catalogos">
      <h2 className="texto-subtitulo" id="revision-catalogos">Revisión de catálogos</h2>
      <p className="texto-suave" aria-live="polite">
        {pendientes} de {activas.length} por revisar.
      </p>
      <div className="importaciones__desplazamiento">
        <table className="importaciones__tabla">
          <thead><tr><th>Fila</th><th>Catálogo</th><th>Valor del archivo</th><th>Coincidencia</th><th>Decisión</th></tr></thead>
          <tbody>
            {activas.map((revision) => {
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
                      disabled={ocupada}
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
                    {estado === "desconocida" && decisiones[clave] && (
                      <label className="importaciones__opcion">
                        <input type="checkbox" checked={alias[clave] ?? false} disabled={ocupada}
                          onChange={(evento) => guardarAlias(clave, evento.target.checked)} />
                        Guardar alias
                      </label>
                    )}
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
  const [vista, setVista] = useState<"contactos" | "inscritos">("contactos");
  return (
    <>
      <nav className="importaciones__modo" aria-label="Tipo de importación">
        <button type="button" className="boton" aria-pressed={vista === "contactos"}
          onClick={() => setVista("contactos")}>Contactos</button>
        <button type="button" className="boton" aria-pressed={vista === "inscritos"}
          onClick={() => setVista("inscritos")}>Inscritos</button>
      </nav>
      {vista === "contactos" ? <ImportarContactos /> : <ImportarInscritos />}
    </>
  );
}

function ImportarContactos() {
  const [archivo, setArchivo] = useState<File | null>(null);
  const [pais, setPais] = useState("BO");
  const [vista, setVista] = useState<VistaPrevia | null>(null);
  const [fila, setFila] = useState("");
  const [mapeo, setMapeo] = useState<Partial<Mapeo>>({});
  const [decisiones, setDecisiones] = useState<Record<string, string>>({});
  const [alias, setAlias] = useState<Record<string, boolean>>({});
  const [telefonos, setTelefonos] = useState<Record<number, boolean>>({});
  const [resultado, setResultado] = useState<ResultadoImportacion | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");
  const ocupada = cargando || guardando;
  const activas = vista?.revisiones.filter((revision) => !revision.requiere_telefono || telefonos[revision.fila]) ?? [];

  async function cargar(configuracion: { hoja?: string | null; fila?: string; mapeo?: Partial<Mapeo> } = {}) {
    if (!archivo) return;
    const formato = archivo.name.split(".").pop()?.toLowerCase();
    if (formato !== "csv" && formato !== "xlsx") {
      setError("Selecciona un archivo CSV o Excel (.xlsx).");
      return;
    }
    if (archivo.size > 5 * 1024 ** 2) {
      setError("El archivo supera el tamaño máximo de 5 MiB.");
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
      setAlias({});
      setTelefonos({});
      setResultado(null);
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

  async function confirmar(datos: DatosImportacion) {
    if (!archivo || !vista) return;
    setGuardando(true);
    setError("");
    try {
      const guardada = await api.post<ResultadoImportacion>("/importaciones/contactos/confirmar", {
        ...datos,
        archivo: await codificar(archivo),
        nombre_archivo: archivo.name,
        formato: archivo.name.split(".").pop()?.toLowerCase(),
        huella: vista.huella,
        hoja: vista.hoja,
        fila_encabezado: vista.fila_encabezado,
        pais,
        mapeo,
        telefonos_confirmados: Object.entries(telefonos).filter(([, elegido]) => elegido).map(([numero]) => Number(numero)),
        decisiones: activas.map((revision) => {
          const clave = idRevision(revision);
          const destino = decisiones[clave];
          return { fila: revision.fila, tipo: revision.tipo, ref_id: destino === "sin_valor" ? null : Number(destino),
            guardar_alias: alias[clave] ?? false };
        }),
      });
      setResultado(guardada);
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : "No se pudo guardar la importación.");
    } finally {
      setGuardando(false);
    }
  }

  return (
    <div className="importaciones" aria-busy={ocupada}>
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
              disabled={ocupada}
              onChange={(evento) => {
                setArchivo(evento.target.files?.[0] ?? null);
                setVista(null);
                setResultado(null);
                setError("");
              }}
            />
          </label>
          <label className="campo">
            <span className="campo__etiqueta">País por defecto</span>
            <select className="campo__control" value={pais} disabled={ocupada} onChange={(evento) => {
              setPais(evento.target.value);
              setVista(null);
              setResultado(null);
            }}>
              {Object.entries(PAISES).map(([codigo, nombre]) => <option key={codigo} value={codigo}>{nombre}</option>)}
            </select>
          </label>
          <button type="submit" className="boton boton--primario" disabled={!archivo || ocupada}>Leer archivo</button>
        </div>
      </form>
      {cargando && <p role="status">Leyendo el archivo…</p>}
      {error && <p className="importaciones__error" role="alert">{error}</p>}
      {resultado && <ResumenImportacion resultado={resultado} />}

      {vista && !resultado && (
        <section className="importaciones__panel" aria-labelledby="columnas-t10">
          <h2 className="texto-subtitulo" id="columnas-t10">Encabezados y columnas</h2>
          <div className="importaciones__controles">
            {vista.hojas.length > 0 && (
              <label className="campo">
                <span className="campo__etiqueta">Hoja</span>
                <select className="campo__control" value={vista.hoja ?? ""} disabled={ocupada} onChange={(evento) => {
                  void cargar({ hoja: evento.target.value });
                }}>
                  {vista.hojas.map((hoja) => <option key={hoja}>{hoja}</option>)}
                </select>
              </label>
            )}
            <label className="campo">
              <span className="campo__etiqueta">Fila de encabezados</span>
              <input className="campo__control" type="number" min={1} value={fila} disabled={ocupada}
                onChange={(evento) => setFila(evento.target.value)} />
            </label>
            <button className="boton" type="button" disabled={ocupada || !filaModificada || Number(fila) < 1}
              onClick={() => void cargar({ hoja: vista.hoja, fila })}>Cambiar encabezado</button>
          </div>
          <div className="importaciones__mapeo">
            {vista.columnas.map(({ numero, nombre }) => (
              <label className="campo" key={numero}>
                <span className="campo__etiqueta">{nombre} · Columna {numero}</span>
                <select className="campo__control" value={mapeo[numero] ?? ""} disabled={ocupada || !!filaModificada}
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
            <button className="boton boton--primario" type="button" disabled={ocupada || !!filaModificada}
              onClick={() => void cargar({ hoja: vista.hoja, fila, mapeo })}>Actualizar vista previa</button>
          )}
        </section>
      )}

      {vista && !resultado && !filaModificada && !mapeoModificado && (
        <>
          {vista.telefonos_probables.length > 0 && (
            <section className="importaciones__panel" aria-labelledby="telefonos-t10">
              <h2 className="texto-subtitulo" id="telefonos-t10">Teléfonos por revisar</h2>
              <p className="texto-suave">Marca los números que reconozcas. Los demás quedan en la descarga de errores.</p>
              {vista.telefonos_probables.map(({ fila, e164, original, motivo }) => (
                <label className="importaciones__opcion" key={fila}>
                  <input type="checkbox" checked={telefonos[fila] ?? false}
                    disabled={ocupada || !e164 || !/^\+[1-9][0-9]{7,14}$/.test(e164)}
                    onChange={(evento) => setTelefonos((previos) => ({ ...previos, [fila]: evento.target.checked }))} />
                  Fila {fila} · {e164 ?? original} · {motivo}
                </label>
              ))}
            </section>
          )}
          <Revisiones vista={vista} activas={activas} decisiones={decisiones} alias={alias} ocupada={guardando}
            cambiar={(clave, valor) => setDecisiones((previas) => ({ ...previas, [clave]: valor }))}
            guardarAlias={(clave, valor) => setAlias((previos) => ({ ...previos, [clave]: valor }))} />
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
          {archivo && (
            <ConfirmarImportacion nombre={archivo.name.replace(/\.(csv|xlsx)$/i, "")} ocupada={ocupada}
              pendientes={activas.filter((revision) => !decisiones[idRevision(revision)]).length}
              telefonoMapeado={Object.values(mapeo).includes("telefono")} confirmar={(datos) => void confirmar(datos)} />
          )}
        </>
      )}
    </div>
  );
}
