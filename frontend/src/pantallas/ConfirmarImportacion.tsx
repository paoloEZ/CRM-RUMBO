import { useEffect, useState, type FormEvent } from "react";

import { api } from "../api/cliente";

type Opcion = { id: number; nombre: string };
type Configuracion = { periodos: Opcion[]; campanias: Opcion[]; sedes: Opcion[]; colegios: Opcion[] };

export type DatosImportacion = {
  periodo_id: number;
  campania_id: number | null;
  campania_nueva: string | null;
  etiqueta: string;
  sede_id: number | null;
  unidad_educativa_id: number | null;
  responsable: string | null;
};

export type ResultadoImportacion = {
  id: number;
  filas_total: number;
  nuevas: number;
  actualizadas: number;
  sin_cambios: number;
  duplicadas: number;
  errores: number;
};

function Opciones({ elementos }: { elementos: Opcion[] }) {
  return elementos.map((elemento) => <option key={elemento.id} value={elemento.id}>{elemento.nombre}</option>);
}

export function ConfirmarImportacion({ nombre, ocupada, pendientes, telefonoMapeado, confirmar }: {
  nombre: string;
  ocupada: boolean;
  pendientes: number;
  telefonoMapeado: boolean;
  confirmar: (datos: DatosImportacion) => void;
}) {
  const [opciones, setOpciones] = useState<Configuracion | null>(null);
  const [error, setError] = useState("");
  const [campania, setCampania] = useState("");

  useEffect(() => {
    const solicitud = new AbortController();
    api.get<Configuracion>("/importaciones/contactos/configuracion", solicitud.signal)
      .then((configuracion) => {
        setOpciones(configuracion);
        if (configuracion.campanias.length === 0) setCampania("nueva");
      })
      .catch((fallo: unknown) => {
        if (!solicitud.signal.aborted) setError(fallo instanceof Error ? fallo.message : "No se pudo cargar la configuración.");
      });
    return () => solicitud.abort();
  }, []);

  function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    const formulario = new FormData(evento.currentTarget);
    const campo = (clave: string) => String(formulario.get(clave) ?? "").trim();
    confirmar({
      periodo_id: Number(campo("periodo")),
      campania_id: campania === "nueva" ? null : Number(campania),
      campania_nueva: campania === "nueva" ? campo("campania_nueva") : null,
      etiqueta: campo("etiqueta"),
      sede_id: Number(campo("sede")) || null,
      unidad_educativa_id: Number(campo("colegio")) || null,
      responsable: campo("responsable") || null,
    });
  }

  return (
    <section className="importaciones__panel" aria-labelledby="confirmar-t10">
      <h2 className="texto-subtitulo" id="confirmar-t10">Confirmar importación</h2>
      {error && <p role="alert">{error}</p>}
      {!opciones && !error && <p role="status">Cargando campañas y catálogos…</p>}
      {opciones && (
        <form onSubmit={enviar} className="importaciones__formulario">
          <fieldset className="importaciones__mapeo importaciones__datos" disabled={ocupada}>
            <label className="campo">
              <span className="campo__etiqueta">Periodo</span>
              <select className="campo__control" name="periodo" required defaultValue={opciones.periodos[0]?.id ?? ""}>
                <option value="" disabled>Selecciona un periodo</option>
                <Opciones elementos={opciones.periodos} />
              </select>
            </label>
            <label className="campo">
              <span className="campo__etiqueta">Campaña</span>
              <select className="campo__control" value={campania} required onChange={(evento) => setCampania(evento.target.value)}>
                <option value="" disabled>Selecciona una campaña</option>
                <Opciones elementos={opciones.campanias} />
                <option value="nueva">Crear campaña</option>
              </select>
            </label>
            {campania === "nueva" && (
              <label className="campo">
                <span className="campo__etiqueta">Nombre de la campaña</span>
                <input className="campo__control" name="campania_nueva" required maxLength={200} />
              </label>
            )}
            <label className="campo">
              <span className="campo__etiqueta">Etiqueta de origen</span>
              <input className="campo__control" name="etiqueta" required maxLength={200} defaultValue={`Base: ${nombre}`.slice(0, 200)} />
            </label>
            <label className="campo">
              <span className="campo__etiqueta">Sede del archivo</span>
              <select className="campo__control" name="sede">
                <option value="">Sin sede</option>
                <Opciones elementos={opciones.sedes} />
              </select>
            </label>
            <label className="campo">
              <span className="campo__etiqueta">Colegio del archivo</span>
              <select className="campo__control" name="colegio">
                <option value="">Sin colegio</option>
                <Opciones elementos={opciones.colegios} />
              </select>
            </label>
            <label className="campo">
              <span className="campo__etiqueta">Responsable del archivo</span>
              <input className="campo__control" name="responsable" maxLength={200} />
            </label>
          </fieldset>
          {!telefonoMapeado && <p>Relaciona una columna con el teléfono para confirmar.</p>}
          {pendientes > 0 && <p>Completa las {pendientes} decisiones de catálogo pendientes.</p>}
          <button type="submit" className="boton boton--primario" disabled={ocupada || pendientes > 0 || !telefonoMapeado}>
            {ocupada ? "Guardando…" : "Guardar importación"}
          </button>
        </form>
      )}
    </section>
  );
}

export function ResumenImportacion({ resultado }: { resultado: ResultadoImportacion }) {
  return (
    <section className="importaciones__panel" aria-labelledby="resumen-t10">
      <h2 className="texto-subtitulo" id="resumen-t10">Importación guardada</h2>
      <p role="status">{resultado.filas_total} filas procesadas.</p>
      <ul className="importaciones__conteos">
        <li><strong>{resultado.nuevas}</strong> nuevas</li>
        <li><strong>{resultado.actualizadas}</strong> actualizadas</li>
        <li><strong>{resultado.sin_cambios}</strong> sin cambios</li>
        <li><strong>{resultado.duplicadas}</strong> duplicadas</li>
        <li><strong>{resultado.errores}</strong> con error o teléfono pendiente</li>
      </ul>
      {resultado.errores > 0 && (
        <a className="boton" href={`/api/importaciones/contactos/${resultado.id}/errores`}>Descargar filas con errores</a>
      )}
    </section>
  );
}
