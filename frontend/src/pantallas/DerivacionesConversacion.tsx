import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { api, ErrorApi } from "../api/cliente";
import { formatoFecha } from "./datosBandeja";

const TIPOS = {
  inscripcion: "Inscripción",
  documentacion: "Documentación",
  factura: "Factura",
  pago_exterior: "Pago desde el exterior",
};

type Tipo = keyof typeof TIPOS;
type Derivacion = {
  id: number;
  tipo: Tipo;
  texto: string;
  estado: string;
  enviada_en: string | null;
  vence_en: string | null;
};

type Campo = { clave: string; etiqueta: string; largo?: number; obligatorio?: boolean };
const CI = { clave: "ci", etiqueta: "CI si aún no está registrado" };
const CAMPOS: Record<Tipo, Campo[]> = {
  inscripcion: [],
  documentacion: [CI, { clave: "documento", etiqueta: "Detalle del documento", largo: 500, obligatorio: true }],
  factura: [
    CI,
    { clave: "numero_factura", etiqueta: "Número de factura", obligatorio: true },
    { clave: "correccion", etiqueta: "Corrección pedida", largo: 500, obligatorio: true },
  ],
  pago_exterior: [{ clave: "pais_residencia", etiqueta: "País de residencia", obligatorio: true }],
};

interface Props {
  ruta: string;
  telefono: string | null;
  actualizar: () => void;
  mostrarFicha: () => void;
}

export function DerivacionesConversacion(props: Props) {
  const [abierto, setAbierto] = useState(false);
  return (
    <div>
      <button type="button" className="boton boton--fantasma" onClick={() => setAbierto(true)}>
        Derivar a Plataforma
      </button>
      {abierto && <DialogoDerivacion {...props} cerrar={() => setAbierto(false)} />}
    </div>
  );
}

function DialogoDerivacion({ ruta, telefono, actualizar, mostrarFicha, cerrar }: Props & { cerrar: () => void }) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const texto = useRef<HTMLTextAreaElement>(null);
  const titulo = useId();
  const [tipo, setTipo] = useState<Tipo>("inscripcion");
  const [pendientes, setPendientes] = useState<Derivacion[] | null>(null);
  const [seleccion, setSeleccion] = useState<Derivacion | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [carga, setCarga] = useState(0);
  const endpoint = ruta + "/derivaciones";

  useEffect(() => {
    const modal = dialogo.current;
    modal?.showModal();
    return () => modal?.close();
  }, []);

  useEffect(() => {
    const controlador = new AbortController();
    api.get<Derivacion[]>(endpoint, controlador.signal).then(setPendientes).catch((falla: unknown) => {
      if (!controlador.signal.aborted) {
        setError(falla instanceof ErrorApi ? falla.message : "No se pudieron cargar los avisos pendientes.");
      }
    });
    return () => controlador.abort();
  }, [endpoint, carga]);

  function reintentar() {
    setError(null);
    setPendientes(null);
    setCarga(carga + 1);
  }

  async function guardar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (ocupado) return;
    const entradas = new FormData(evento.currentTarget);
    const campos = Object.fromEntries([...entradas].filter(([, valor]) => typeof valor === "string" && valor.trim()));
    setError(null);
    setOcupado(true);
    try {
      setSeleccion(await api.post<Derivacion>(endpoint, { ...campos, tipo }));
      actualizar();
    } catch (falla: unknown) {
      setError(falla instanceof ErrorApi ? falla.message : "No se pudo preparar el aviso.");
      if (falla instanceof ErrorApi && falla.estado === 409) setCarga((anterior) => anterior + 1);
    } finally {
      setOcupado(false);
    }
  }

  async function copiar() {
    if (!seleccion) return;
    try {
      await navigator.clipboard.writeText(seleccion.texto);
      setMensaje("Aviso copiado.");
    } catch {
      texto.current?.focus();
      texto.current?.select();
      setMensaje("Copia el texto seleccionado con el teclado.");
    }
  }

  async function confirmarEnvio() {
    if (!seleccion || ocupado) return;
    setOcupado(true);
    setError(null);
    setMensaje(null);
    try {
      setSeleccion(await api.post<Derivacion>(`${endpoint}/${seleccion.id}/confirmar-envio`));
      actualizar();
    } catch (falla: unknown) {
      setError(falla instanceof ErrorApi ? falla.message : "No se pudo registrar el envío.");
    } finally {
      setOcupado(false);
    }
  }

  async function descartar() {
    if (!seleccion || ocupado) return;
    setOcupado(true);
    setError(null);
    setMensaje(null);
    try {
      await api.eliminar(`${endpoint}/${seleccion.id}`);
      setSeleccion(null);
      reintentar();
    } catch (falla: unknown) {
      setError(falla instanceof ErrorApi ? falla.message : "No se pudo descartar el aviso.");
    } finally {
      setOcupado(false);
    }
  }

  return (
    <dialog ref={dialogo} className="tarjeta chat__dialogo" aria-labelledby={titulo}
      onCancel={(evento) => { evento.preventDefault(); if (!ocupado) cerrar(); }}>
      <h3 id={titulo}>Derivar a Plataforma</h3>
      {pendientes === null && !error && <p role="status">Cargando avisos pendientes…</p>}
      {pendientes === null && error && (
        <button type="button" className="boton boton--fantasma" onClick={reintentar}>Volver a cargar</button>
      )}
      {!seleccion && pendientes !== null && (
        <>
          {pendientes.length > 0 && (
            <ul aria-label="Avisos pendientes">
              {pendientes.map((aviso) => (
                <li key={aviso.id}>
                  <button type="button" className="boton boton--fantasma" disabled={ocupado}
                    onClick={() => { setError(null); setSeleccion(aviso); }}>
                    Abrir aviso pendiente de {TIPOS[aviso.tipo].toLowerCase()}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <form onSubmit={(evento) => void guardar(evento)}>
            <label>Tipo de derivación
              <select value={tipo} onChange={(evento) => { setTipo(evento.target.value as Tipo); setError(null); }}
                disabled={ocupado}>
                {Object.entries(TIPOS).map(([valor, etiqueta]) => <option key={valor} value={valor}>{etiqueta}</option>)}
              </select>
            </label>
            {!telefono && tipo !== "factura" && (
              <label>Teléfono con código de país
                <input name="telefono" type="tel" required maxLength={16} pattern="\+[1-9][0-9]{7,14}"
                  placeholder="+59170002031" disabled={ocupado} />
              </label>
            )}
            {CAMPOS[tipo].map(({ clave, etiqueta, largo, obligatorio }) => (
              <label key={clave}>{etiqueta}
                {largo
                  ? <textarea name={clave} required={obligatorio} maxLength={largo} disabled={ocupado} />
                  : <input name={clave} required={obligatorio} maxLength={160} disabled={ocupado} />}
              </label>
            ))}
            <div className="chat__acciones">
              <button type="button" className="boton boton--fantasma" disabled={ocupado}
                onClick={() => { cerrar(); mostrarFicha(); }}>Ver ficha</button>
              <button type="submit" className="boton boton--primario" disabled={ocupado}>
                {ocupado ? "Preparando…" : "Preparar aviso"}
              </button>
            </div>
          </form>
        </>
      )}
      {seleccion && (
        <>
          <label>Aviso para Plataforma
            <textarea ref={texto} value={seleccion.texto} readOnly rows={seleccion.texto.split("\n").length + 1} />
          </label>
          {seleccion.estado === "pendiente_envio" ? (
            <>
              <p>Envía el aviso por WhatsApp interno y registra el envío aquí.</p>
              <div className="chat__acciones">
                <button type="button" className="boton boton--fantasma" disabled={ocupado}
                  onClick={() => void copiar()}>Copiar aviso</button>
                <button type="button" className="boton boton--primario" disabled={ocupado}
                  onClick={() => void confirmarEnvio()}>{ocupado ? "Guardando…" : "Marcar como enviada"}</button>
                <button type="button" className="boton boton--fantasma" disabled={ocupado}
                  onClick={() => void descartar()}>Descartar aviso</button>
              </div>
            </>
          ) : (
            <p role="status">Envío registrado.
              {seleccion.vence_en && ` Plazo de confirmación hasta el ${formatoFecha.format(new Date(seleccion.vence_en))}`}
            </p>
          )}
        </>
      )}
      {mensaje && <p role="status">{mensaje}</p>}
      {error && <p role="alert" className="aviso aviso--critico">{error}</p>}
      <button type="button" className="boton boton--fantasma" disabled={ocupado} onClick={cerrar}>Volver al chat</button>
    </dialog>
  );
}
