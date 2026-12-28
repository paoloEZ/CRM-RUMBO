import { useEffect, useState, type FormEvent } from "react";

import { api } from "../api/cliente";
import "./reportes.css";

type Rango = { desde: string; hasta: string };
type Columnas = Record<string, string>;
type Fila = Record<string, number | string | null>;
type Informe = Rango & {
  columnas: { diario: Columnas; metricas: Columnas; pendientes: Columnas };
  diario: Fila[];
  consolidado: { total: Fila; por_funcionario: Fila[]; por_sede: Fila[] };
  indicadores: { nombre: string; valor: number | null; porcentaje: boolean }[];
  pendientes: Fila[];
};

const NUMERO = new Intl.NumberFormat("es-BO", { maximumFractionDigits: 1 });
const PORCENTAJE = new Intl.NumberFormat("es-BO", { style: "percent", maximumFractionDigits: 1 });

function hoyEnBolivia() {
  const partes = new Intl.DateTimeFormat("es-BO", {
    timeZone: "America/La_Paz", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date());
  return ["year", "month", "day"].map((tipo) => partes.find(({ type }) => type === tipo)?.value).join("-");
}

function fechaLocal(fecha: string) {
  return fecha.split("-").reverse().join("/");
}

function Tabla({ titulo, columnas, filas }: { titulo: string; columnas: Columnas; filas: Fila[] }) {
  const encabezados = Object.entries(columnas);
  return (
    <section className="reporte__seccion">
      <h2 className="texto-subtitulo">{titulo}</h2>
      {filas.length === 0 ? <p className="texto-suave">No hay registros para las fechas seleccionadas.</p> : (
        <div className="reporte__tabla" role="region" aria-label={titulo} tabIndex={0}>
          <table aria-label={titulo}>
            <thead><tr>{encabezados.map(([clave, tituloColumna]) => (
              <th key={clave} scope="col">{tituloColumna}</th>
            ))}</tr></thead>
            <tbody>{filas.map((fila, indice) => (
              <tr key={indice}>{encabezados.map(([clave]) => {
                const valor = fila[clave];
                return (
                  <td key={clave} className={clave === "observaciones" ? "reporte__observaciones" : undefined}>
                    {clave === "fecha" && typeof valor === "string" ? fechaLocal(valor)
                      : typeof valor === "number" && clave !== "conversacion_id" ? NUMERO.format(valor) : valor ?? "—"}
                  </td>
                );
              })}</tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function Reportes() {
  const [rango, setRango] = useState<Rango>(() => {
    const hoy = hoyEnBolivia();
    return { desde: hoy, hasta: hoy };
  });
  const [fechas, setFechas] = useState(rango);
  const [vista, setVista] = useState<"diario" | "consolidado">("diario");
  const [informe, setInforme] = useState<Informe | null>(null);
  const [error, setError] = useState("");
  const parametros = new URLSearchParams(rango).toString();

  useEffect(() => {
    const peticion = new AbortController();
    api.get<Informe>(`/reportes/jornada?${parametros}`, peticion.signal)
      .then((datos) => { if (!peticion.signal.aborted) setInforme(datos); })
      .catch((fallo: unknown) => {
        if (!peticion.signal.aborted) {
          setError(fallo instanceof Error ? fallo.message : "No se pudo cargar el informe.");
        }
      });
    return () => peticion.abort();
  }, [rango, parametros]);

  function consultar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setInforme(null);
    setError("");
    setRango({ ...fechas });
  }

  return (
    <section className="reporte">
      <h1 className="texto-titulo">Informe de telemarketing</h1>
      <form className="reporte__filtros" onSubmit={consultar}>
        <label className="campo">
          <span className="campo__etiqueta">Desde</span>
          <input className="campo__control" type="date" required value={fechas.desde}
            onChange={(evento) => setFechas({ ...fechas, desde: evento.target.value })} />
        </label>
        <label className="campo">
          <span className="campo__etiqueta">Hasta</span>
          <input className="campo__control" type="date" required value={fechas.hasta} min={fechas.desde}
            onChange={(evento) => setFechas({ ...fechas, hasta: evento.target.value })} />
        </label>
        <button className="boton boton--primario" type="submit">Consultar</button>
        {informe && <a className="boton" href={`/api/reportes/jornada/excel?${parametros}`}>
          Descargar Excel
        </a>}
      </form>
      <div className="reporte__vistas" role="group" aria-label="Vista del informe">
        <button className="boton" type="button" aria-pressed={vista === "diario"}
          onClick={() => setVista("diario")}>Informe diario</button>
        <button className="boton" type="button" aria-pressed={vista === "consolidado"}
          onClick={() => setVista("consolidado")}>Consolidado</button>
      </div>
      {error && <p className="reporte__error" role="alert">{error}</p>}
      {!informe && !error && <p className="texto-suave" role="status">Cargando informe…</p>}
      {informe && <>
        <p className="texto-suave">
          {fechaLocal(informe.desde)}{informe.hasta !== informe.desde && ` al ${fechaLocal(informe.hasta)}`} · Hora de Bolivia
        </p>
        {vista === "diario" ? <Tabla titulo="Actividad por día, funcionario y sede"
          columnas={informe.columnas.diario} filas={informe.diario} /> : <>
          <section className="reporte__seccion">
            <h2 className="texto-subtitulo">Indicadores del período</h2>
            <dl className="reporte__indicadores">{informe.indicadores.map(({ nombre, valor, porcentaje }) => (
              <div key={nombre}>
                <dt>{nombre}</dt>
                <dd>{valor === null ? "—" : (porcentaje ? PORCENTAJE : NUMERO).format(valor)}</dd>
              </div>
            ))}</dl>
          </section>
          <Tabla titulo="Totales del período" columnas={informe.columnas.metricas} filas={[informe.consolidado.total]} />
          <Tabla titulo="Rendimiento por funcionario"
            columnas={{ funcionario: "Funcionario", ...informe.columnas.metricas }} filas={informe.consolidado.por_funcionario} />
          <Tabla titulo="Movimiento por sede"
            columnas={{ sede: "Sede", ...informe.columnas.metricas }} filas={informe.consolidado.por_sede} />
          <Tabla titulo={`Pendientes al cierre del ${fechaLocal(informe.hasta)}`}
            columnas={informe.columnas.pendientes} filas={informe.pendientes} />
        </>}
      </>}
    </section>
  );
}
