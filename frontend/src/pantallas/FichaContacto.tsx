import { useEffect, useState, type FormEvent } from "react";

import { api, ErrorApi } from "../api/cliente";
import { ETAPAS, formatoFecha } from "./datosBandeja";

const TIPOS: Record<string, string> = {
  sin_clasificar: "Sin clasificar", prospecto: "Prospecto", estudiante: "Estudiante", tutor: "Tutor", otro: "Otro",
};
const SEXOS: Record<string, string> = {
  femenino: "Femenino", masculino: "Masculino", prefiere_no_decir: "Prefiere no decir",
};
const NIVELES: Record<string, string> = {
  colegio: "Colegio", bachiller: "Bachiller", universitario: "Universitario", profesional: "Profesional", otro: "Otro",
};
const PARENTESCOS: Record<string, string> = { padre: "Padre", madre: "Madre", tutor_legal: "Tutor legal", otro: "Otro" };
const ACCIONES_ETAPA: Record<string, string> = {
  informado: "Marcar como informado", en_seguimiento: "Pasar a seguimiento", perdido: "Marcar como perdido",
};
const ORIGENES: Record<string, string> = { manual: "Manual", sistema: "Sistema", ia: "IA" };
const MOTIVOS_CIERRE: Record<string, string> = {
  resuelta: "Resuelta", derivada: "Derivada", sin_respuesta: "Sin respuesta", no_aplica: "No aplica", duplicada: "Duplicada",
};

interface Anterior {
  id: number;
  linea: string;
  operador: string | null;
  abierta_en: string;
  motivo_cierre: string | null;
}

interface CambioEtapa {
  etapa_anterior: string | null;
  etapa_nueva: string;
  origen: string;
  autor: string | null;
  creado_en: string;
}

export interface DatosFicha {
  editable: boolean;
  revision: string;
  telefono: string | null;
  email: string | null;
  tipo_contacto: string;
  edad: number | null;
  fecha_nacimiento: string | null;
  sexo: string | null;
  nivel_academico: string | null;
  departamento_id: number | null;
  departamento: string | null;
  localidad: string | null;
  tutor: string | null;
  tutor_parentesco: string | null;
  tutor_telefono: string | null;
  periodo: string | null;
  periodo_captacion: string | null;
  etapa: string | null;
  carrera: string | null;
  carrera_id: number | null;
  sede_lead: string | null;
  sede_id: number | null;
  carreras_adicionales: number[];
  nombres_carreras_adicionales: string[];
  completa: boolean;
  intencion_inscripcion_en: string | null;
  motivo_perdida: string | null;
  motivo_perdida_detalle: string | null;
  etapas_manuales: string[];
  historial_etapas: CambioEtapa[];
  anteriores: Anterior[];
}

interface Opcion { id: number; nombre: string }
interface Catalogos {
  sedes: Opcion[];
  carreras: Opcion[];
  departamentos: Opcion[];
  motivos_perdida: Opcion[];
}

interface Props {
  ficha: DatosFicha;
  nombre: string | null;
  ruta: string;
  actualizar: () => void;
  abrirHistorial: (id: number) => void;
}

export function FichaContacto({ ficha, nombre, ruta, actualizar, abrirHistorial }: Props) {
  const [editando, setEditando] = useState(false);
  const [guardada, setGuardada] = useState(false);

  return (
    <aside id="ficha-contacto" className="ficha tarjeta" aria-labelledby="titulo-ficha">
      <div className="ficha__encabezado">
        <h2 id="titulo-ficha" className="texto-subtitulo">Ficha del contacto</h2>
        {ficha.editable && !editando && (
          <button type="button" className="boton boton--fantasma" onClick={() => {
            setGuardada(false);
            setEditando(true);
          }}>Editar ficha</button>
        )}
      </div>
      {guardada && <p role="status" className="texto-pequeno">Ficha guardada.</p>}
      {editando && ficha.editable ? (
        <EditorFicha ficha={ficha} nombre={nombre} ruta={ruta} cancelar={() => setEditando(false)}
          guardado={() => { setEditando(false); setGuardada(true); actualizar(); }} />
      ) : (
        <>
          <dl>
            <dt>Nombre</dt><dd>{nombre || "Sin registrar"}</dd>
            <dt>Tipo</dt><dd>{TIPOS[ficha.tipo_contacto]}</dd>
            <dt>Teléfono</dt><dd>{ficha.telefono ?? "Sin registrar"}</dd>
            <dt>Correo</dt><dd>{ficha.email ?? "Sin registrar"}</dd>
            <dt>Edad</dt><dd>{ficha.edad === null ? "Sin registrar" : `${ficha.edad} años`}</dd>
            <dt>Sexo</dt><dd>{ficha.sexo ? SEXOS[ficha.sexo] : "Sin registrar"}</dd>
            {ficha.nivel_academico && <><dt>Nivel</dt><dd>{NIVELES[ficha.nivel_academico]}</dd></>}
            {ficha.departamento && <><dt>Departamento</dt><dd>{ficha.departamento}</dd></>}
            {ficha.localidad && <><dt>Localidad</dt><dd>{ficha.localidad}</dd></>}
          </dl>
          {ficha.edad !== null && ficha.edad < 18 && (
            <>
              <p className="aviso texto-pequeno">Menor de edad</p>
              <dl>
                <dt>Tutor</dt><dd>{ficha.tutor ?? "Sin registrar"}</dd>
                {ficha.tutor_parentesco && <><dt>Parentesco</dt><dd>{PARENTESCOS[ficha.tutor_parentesco]}</dd></>}
                {ficha.tutor_telefono && <><dt>Celular del tutor</dt><dd>{ficha.tutor_telefono}</dd></>}
              </dl>
            </>
          )}
        </>
      )}
      <h3>Lead del periodo</h3>
      {ficha.periodo ? (
        <>
          <p className="texto-pequeno texto-suave">{ficha.completa ? "Ficha mínima completa" : "Ficha mínima incompleta"}</p>
          <dl>
            <dt>Periodo</dt><dd>{ficha.periodo}</dd>
            <dt>Etapa</dt><dd>{ficha.etapa ? ETAPAS[ficha.etapa] : "Sin etapa"}</dd>
            <dt>Carrera</dt><dd>{ficha.carrera ?? "Sin registrar"}</dd>
            <dt>Sede</dt><dd>{ficha.sede_lead ?? "Sin registrar"}</dd>
            {ficha.nombres_carreras_adicionales.length > 0 && (
              <><dt>Otras carreras</dt><dd>{ficha.nombres_carreras_adicionales.join(", ")}</dd></>
            )}
            {ficha.motivo_perdida && <><dt>Motivo</dt><dd>{ficha.motivo_perdida}{ficha.motivo_perdida_detalle ? ` · ${ficha.motivo_perdida_detalle}` : ""}</dd></>}
            {ficha.intencion_inscripcion_en && (
              <><dt>Intención de inscripción</dt><dd>{formatoFecha.format(new Date(ficha.intencion_inscripcion_en))}</dd></>
            )}
          </dl>
        </>
      ) : <p className="texto-suave">{ficha.periodo_captacion ? "Sin lead en el periodo vigente." : "Fuera del periodo de captación."}</p>}
      {ficha.historial_etapas.length > 0 && (
        <details>
          <summary>Historial de etapas</summary>
          <ol className="ficha__historial">
            {ficha.historial_etapas.map((cambio, indice) => (
              <li key={indice}>
                <strong>{cambio.etapa_anterior ? `${ETAPAS[cambio.etapa_anterior]} → ` : ""}{ETAPAS[cambio.etapa_nueva]}</strong>
                <p className="texto-pequeno texto-suave">
                  {formatoFecha.format(new Date(cambio.creado_en))} · {cambio.autor ? `${cambio.autor} · ` : ""}{ORIGENES[cambio.origen]}
                </p>
              </li>
            ))}
          </ol>
        </details>
      )}
      <h3>Conversaciones anteriores</h3>
      {ficha.anteriores.length === 0 ? <p className="texto-suave">No hay conversaciones cerradas.</p> : (
        <ul className="ficha__historial">
          {ficha.anteriores.map((anterior) => (
            <li key={anterior.id}>
              <button type="button" onClick={() => abrirHistorial(anterior.id)}>
                <strong>{anterior.linea}</strong>
                <span>{formatoFecha.format(new Date(anterior.abierta_en))} · {anterior.operador ?? "Sin operador"}</span>
                <span>{anterior.motivo_cierre ? MOTIVOS_CIERRE[anterior.motivo_cierre] : "Sin motivo registrado"}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}

function lista(opciones: Record<string, string>) {
  return Object.entries(opciones).map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>);
}

function opcionesCatalogo(opciones: Opcion[], actual: string, nombreActual?: string | null) {
  return <>
    <option value="">Sin seleccionar</option>
    {actual && !opciones.some((opcion) => String(opcion.id) === actual) && <option value={actual}>{nombreActual}</option>}
    {opciones.map((opcion) => <option key={opcion.id} value={opcion.id}>{opcion.nombre}</option>)}
  </>;
}

function borrador(ficha: DatosFicha, nombre: string | null) {
  return {
    nombre: nombre ?? "", tipo: ficha.tipo_contacto, sexo: ficha.sexo ?? "",
    fecha_nacimiento: ficha.fecha_nacimiento ?? "", edad_declarada: ficha.fecha_nacimiento ? "" : String(ficha.edad ?? ""),
    nivel_academico: ficha.nivel_academico ?? "", departamento_id: String(ficha.departamento_id ?? ""),
    localidad: ficha.localidad ?? "", sede_id: String(ficha.sede_id ?? ""), carrera_id: String(ficha.carrera_id ?? ""),
    tutor: ficha.tutor ?? "", tutor_parentesco: ficha.tutor_parentesco ?? "", tutor_telefono: ficha.tutor_telefono ?? "",
  };
}

function EditorFicha({ ficha, nombre, ruta, cancelar, guardado }: {
  ficha: DatosFicha; nombre: string | null; ruta: string; cancelar: () => void; guardado: () => void;
}) {
  const [inicial] = useState(() => borrador(ficha, nombre));
  const [revision] = useState(ficha.revision);
  const [campos, setCampos] = useState(inicial);
  const [catalogos, setCatalogos] = useState<Catalogos | null>(null);
  const [carrerasIniciales] = useState(ficha.carreras_adicionales);
  const [adicionales, setAdicionales] = useState(carrerasIniciales);
  const [etapa, setEtapa] = useState("");
  const [motivo, setMotivo] = useState("");
  const [motivoDetalle, setMotivoDetalle] = useState("");
  const [intencion, setIntencion] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const hoy = new Intl.DateTimeFormat("sv-SE", { timeZone: "America/La_Paz" }).format(new Date());
  const menor = campos.fecha_nacimiento
    ? Number(hoy.slice(0, 4)) - Number(campos.fecha_nacimiento.slice(0, 4))
      - Number(hoy.slice(5) < campos.fecha_nacimiento.slice(5)) < 18
    : campos.edad_declarada !== "" && Number(campos.edad_declarada) < 18;
  const editarLead = campos.tipo === "prospecto" && ficha.periodo_captacion !== null && ficha.etapa !== "inscrito";
  const campo = (clave: keyof typeof campos, valor: string) => setCampos((actual) => ({ ...actual, [clave]: valor }));

  useEffect(() => {
    const controlador = new AbortController();
    api.get<Catalogos>("/bandeja/catalogos-ficha", controlador.signal)
      .then((datos) => { if (!controlador.signal.aborted) setCatalogos(datos); })
      .catch(() => { if (!controlador.signal.aborted) setError("No se pudieron cargar los catálogos."); });
    return () => controlador.abort();
  }, []);

  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (enviando) return;
    const cambios: Record<string, unknown> = { revision };
    for (const clave of ["nombre", "tipo", "sexo", "fecha_nacimiento", "edad_declarada", "nivel_academico",
      "departamento_id", "localidad", "sede_id", "carrera_id"] as const) {
      if (campos[clave] === inicial[clave] || (!editarLead && ["sede_id", "carrera_id"].includes(clave))) continue;
      const dato = campos[clave].trim();
      cambios[clave] = dato ? (clave.endsWith("_id") || clave === "edad_declarada" ? Number(dato) : dato) : null;
    }
    if (menor && (campos.tutor !== inicial.tutor || campos.tutor_parentesco !== inicial.tutor_parentesco
        || campos.tutor_telefono !== inicial.tutor_telefono)) {
      cambios.tutor = campos.tutor.trim() ? {
        nombre: campos.tutor.trim(), parentesco: campos.tutor_parentesco, telefono: campos.tutor_telefono.trim() || null,
      } : null;
    }
    if (editarLead) {
      if (adicionales !== carrerasIniciales) cambios.carreras_adicionales = adicionales;
      if (intencion) cambios.intencion_inscripcion = true;
      if (etapa) cambios.etapa = etapa;
      if (etapa === "perdido") {
        cambios.motivo_id = Number(motivo);
        cambios.motivo_detalle = motivoDetalle.trim() || null;
      }
    }
    setEnviando(true);
    setError(null);
    try {
      await api.patch(ruta + "/ficha", cambios);
      guardado();
    } catch (falla) {
      setError(falla instanceof ErrorApi ? falla.message : "No se pudo guardar la ficha.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form className="ficha__edicion" onSubmit={(evento) => void guardar(evento)}>
      <fieldset disabled={enviando}>
        <legend>Datos del contacto</legend>
        <label>Nombre<input value={campos.nombre} maxLength={160} onChange={(e) => campo("nombre", e.target.value)} /></label>
        <label>Tipo de contacto<select value={campos.tipo} onChange={(e) => campo("tipo", e.target.value)}>{lista(TIPOS)}</select></label>
        <label>Fecha de nacimiento<input type="date" value={campos.fecha_nacimiento} max={hoy}
          onChange={(e) => campo("fecha_nacimiento", e.target.value)} /></label>
        <label>Edad declarada<input type="number" min={10} max={99} value={campos.edad_declarada}
          disabled={Boolean(campos.fecha_nacimiento)} onChange={(e) => campo("edad_declarada", e.target.value)} /></label>
        <label>Sexo<select value={campos.sexo} onChange={(e) => campo("sexo", e.target.value)}>
          <option value="">Sin registrar</option>{lista(SEXOS)}</select></label>
        <label>Nivel académico<select value={campos.nivel_academico} onChange={(e) => campo("nivel_academico", e.target.value)}>
          <option value="">Sin registrar</option>{lista(NIVELES)}</select></label>
        <label>Departamento<select value={campos.departamento_id} disabled={!catalogos}
          onChange={(e) => campo("departamento_id", e.target.value)}>
          {opcionesCatalogo(catalogos?.departamentos ?? [], campos.departamento_id, ficha.departamento)}</select></label>
        <label>Localidad<input value={campos.localidad} maxLength={160} onChange={(e) => campo("localidad", e.target.value)} /></label>
      </fieldset>
      {menor && (
        <fieldset disabled={enviando}>
          <legend>Tutor del menor</legend>
          <label>Nombre del tutor<input value={campos.tutor} maxLength={160}
            required={Boolean(campos.tutor_parentesco || campos.tutor_telefono.trim())}
            onChange={(e) => campo("tutor", e.target.value)} /></label>
          <label>Parentesco<select value={campos.tutor_parentesco} required={Boolean(campos.tutor.trim())}
            onChange={(e) => campo("tutor_parentesco", e.target.value)}>
            <option value="">Sin registrar</option>{lista(PARENTESCOS)}</select></label>
          <label>Celular del tutor<input type="tel" value={campos.tutor_telefono} maxLength={32}
            onChange={(e) => campo("tutor_telefono", e.target.value)} /></label>
        </fieldset>
      )}
      {editarLead && (
        <fieldset disabled={enviando || !catalogos}>
          <legend>Interés · {ficha.periodo_captacion}</legend>
          <label>Sede de interés<select value={campos.sede_id} onChange={(e) => campo("sede_id", e.target.value)}>
            {opcionesCatalogo(catalogos?.sedes ?? [], campos.sede_id, ficha.sede_lead)}</select></label>
          <label>Carrera de interés<select value={campos.carrera_id} onChange={(e) => campo("carrera_id", e.target.value)}>
            {opcionesCatalogo(catalogos?.carreras ?? [], campos.carrera_id, ficha.carrera)}</select></label>
          <details>
            <summary>Otras carreras de interés</summary>
            <div className="ficha__intereses">
              {catalogos?.carreras.filter((opcion) => String(opcion.id) !== campos.carrera_id).map((opcion) => (
                <label key={opcion.id} className="ficha__opcion">
                  <input type="checkbox" checked={adicionales.includes(opcion.id)} onChange={(e) => {
                    const agregar = e.target.checked;
                    setAdicionales((previas) => agregar ? [...previas, opcion.id] : previas.filter((id) => id !== opcion.id));
                  }} /> {opcion.nombre}
                </label>
              ))}
            </div>
          </details>
          <label className="ficha__opcion">
            <input type="checkbox" checked={intencion || Boolean(ficha.intencion_inscripcion_en)}
              disabled={Boolean(ficha.intencion_inscripcion_en)} onChange={(e) => setIntencion(e.target.checked)} />
            Intención de inscribirse
          </label>
          {ficha.etapas_manuales.length > 0 && (
            <label>Etapa del lead<select value={etapa} onChange={(e) => setEtapa(e.target.value)}>
              <option value="">Mantener etapa</option>
              {ficha.etapas_manuales.map((id) => <option key={id} value={id}>{ACCIONES_ETAPA[id]}</option>)}
            </select></label>
          )}
          {etapa === "perdido" && (
            <>
              <label>Motivo de pérdida<select value={motivo} required onChange={(e) => setMotivo(e.target.value)}>
                {opcionesCatalogo(catalogos?.motivos_perdida ?? [], motivo)}</select></label>
              <label>Detalle del motivo<textarea value={motivoDetalle} maxLength={500}
                onChange={(e) => setMotivoDetalle(e.target.value)} /></label>
            </>
          )}
        </fieldset>
      )}
      {error && <p role="alert" className="aviso aviso--critico">{error}</p>}
      <div className="chat__acciones">
        <button type="button" className="boton boton--fantasma" disabled={enviando} onClick={cancelar}>Cancelar</button>
        <button type="submit" className="boton boton--primario" disabled={enviando || (!catalogos && editarLead)}>
          {enviando ? "Guardando…" : "Guardar ficha"}
        </button>
      </div>
    </form>
  );
}
