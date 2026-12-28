import { useEffect, useState, type FormEvent } from "react";

import { api } from "../api/cliente";
import { PAISES } from "./paisesImportacion";

type Opcion = { id: number; nombre: string };
type Configuracion = { periodos: Opcion[]; sedes: Opcion[] };
const METODOS = { ci: "CI", telefono: "Teléfono", nombre_fecha_nacimiento: "Nombre y fecha de nacimiento" };
const ESTADOS = {
  automatico: "Coincidencia automática",
  manual: "Coincidencia manual",
  revision: "Por revisar",
  sin_coincidencia: "Sin coincidencia",
  error: "Error",
};

type Resultado = {
  filas_total: number;
  nuevos: number;
  actualizados: number;
  sin_cambios: number;
  duplicados: number;
  errores: number;
  automaticos: number;
  manuales: number;
  revision: number;
  sin_coincidencia: number;
  fechas_dudosas: number;
  leads_inscritos: number;
  por_metodo: Partial<Record<keyof typeof METODOS, number>>;
  detalle: { fila: number; nombre: string; estado: keyof typeof ESTADOS; motivos: string[] }[];
};

function ResumenInscritos({ resultado: r }: { resultado: Resultado }) {
  return (
    <section className="importaciones__panel" aria-labelledby="resultado-inscritos">
      <h2 className="texto-subtitulo" id="resultado-inscritos">Cruce completado</h2>
      <p role="status">{r.filas_total} filas procesadas. {r.leads_inscritos} leads pasaron a Inscrito.</p>
      <ul className="importaciones__conteos">
        <li><strong>{r.automaticos}</strong> coincidencias automáticas</li>
        {Object.entries(METODOS).map(([metodo, etiqueta]) => {
          const total = r.por_metodo[metodo as keyof typeof METODOS];
          return total ? <li key={metodo}>{etiqueta} · <strong>{total}</strong></li> : null;
        })}
        {r.manuales > 0 && <li><strong>{r.manuales}</strong> manuales conservadas</li>}
        <li><strong>{r.sin_coincidencia}</strong> sin coincidencia</li>
        <li><strong>{r.revision}</strong> por revisar</li>
        <li><strong>{r.fechas_dudosas}</strong> con fechas dudosas</li>
        <li><strong>{r.errores}</strong> con error</li>
      </ul>
      <p className="texto-suave">
        {r.nuevos} nuevos · {r.actualizados} actualizados · {r.sin_cambios} sin cambios · {r.duplicados} duplicados en el archivo
      </p>
      {r.detalle.length > 0 && (
        <div className="importaciones__desplazamiento">
          <table className="importaciones__tabla">
            <thead><tr><th>Fila</th><th>Inscrito</th><th>Resultado</th><th>Observaciones</th></tr></thead>
            <tbody>
              {r.detalle.map(({ fila, nombre, estado, motivos }) => (
                <tr key={fila}>
                  <td>{fila}</td><td>{nombre || "—"}</td><td>{ESTADOS[estado]}</td><td>{motivos.join(" · ") || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function ImportarInscritos() {
  const [config, setConfig] = useState<Configuracion | null>(null);
  const [archivo, setArchivo] = useState<File | null>(null);
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const solicitud = new AbortController();
    api.get<Configuracion>("/importaciones/contactos/configuracion", solicitud.signal)
      .then(setConfig)
      .catch((fallo: unknown) => {
        if (!solicitud.signal.aborted) setError(fallo instanceof Error ? fallo.message : "No se pudo cargar la configuración.");
      });
    return () => solicitud.abort();
  }, []);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (!archivo) return;
    const formato = archivo.name.split(".").pop()?.toLowerCase();
    if (formato !== "xlsx" && formato !== "csv") {
      setError("Selecciona un archivo Excel (.xlsx) o CSV.");
      return;
    }
    const opciones = new FormData(evento.currentTarget);
    const consulta = new URLSearchParams({ formato, nombre_archivo: archivo.name });
    for (const [clave, valor] of opciones.entries()) {
      if (typeof valor === "string" && valor.trim()) consulta.set(clave, valor.trim());
    }
    setError("");
    setResultado(null);
    setCargando(true);
    try {
      setResultado(await api.subir<Resultado>(`/importaciones/inscritos/confirmar?${consulta}`, archivo));
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : "No se pudo importar el archivo.");
    } finally {
      setCargando(false);
    }
  }

  return (
    <div className="importaciones" aria-busy={cargando}>
      <h1 className="texto-titulo">Importación de inscritos</h1>
      {error && <p role="alert" className="importaciones__error">{error}</p>}
      {!config && !error && <p role="status">Cargando periodos y sedes…</p>}
      {config && (
        <form className="importaciones__panel" onSubmit={(evento) => void enviar(evento)}>
          <fieldset className="importaciones__mapeo importaciones__datos" disabled={cargando}>
            <label className="campo">
              <span className="campo__etiqueta">Archivo de Plataforma</span>
              <input className="campo__control" type="file" accept=".xlsx,.csv" required
                onChange={(evento) => { setArchivo(evento.target.files?.[0] ?? null); setResultado(null); }} />
            </label>
            <label className="campo">
              <span className="campo__etiqueta">Periodo</span>
              <select className="campo__control" name="periodo_id" defaultValue={config.periodos[0]?.id ?? ""} required>
                <option value="" disabled>Selecciona un periodo</option>
                {config.periodos.map(({ id, nombre }) => <option key={id} value={id}>{nombre}</option>)}
              </select>
            </label>
            <label className="campo">
              <span className="campo__etiqueta">Sede del archivo</span>
              <select className="campo__control" name="sede_id">
                <option value="">Según el archivo</option>
                {config.sedes.map(({ id, nombre }) => <option key={id} value={id}>{nombre}</option>)}
              </select>
            </label>
            <label className="campo">
              <span className="campo__etiqueta">País por defecto</span>
              <select className="campo__control" name="pais" defaultValue="BO">
                {Object.entries(PAISES).map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
              </select>
            </label>
            <label className="campo">
              <span className="campo__etiqueta">Hoja de Excel</span>
              <input className="campo__control" name="hoja" placeholder="Primera hoja con datos" maxLength={100} />
            </label>
            <label className="campo">
              <span className="campo__etiqueta">Fila de encabezados</span>
              <input className="campo__control" name="fila_encabezado" type="number" min={1} max={32767}
                placeholder="Detección automática" />
            </label>
          </fieldset>
          <button type="submit" className="boton boton--primario" disabled={cargando || !archivo}>
            {cargando ? "Importando…" : "Importar y cruzar"}
          </button>
        </form>
      )}
      {resultado && <ResumenInscritos resultado={resultado} />}
    </div>
  );
}
