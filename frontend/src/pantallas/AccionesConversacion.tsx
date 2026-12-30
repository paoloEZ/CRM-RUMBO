import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react";

import { api, ErrorApi } from "../api/cliente";

const ACCIONES = { tomar: "Tomar", transferir: "Transferir", cerrar: "Cerrar" } as const;
const MENSAJES = {
  tomar: "Tomaste la conversación.",
  transferir: "Transferiste la conversación.",
  cerrar: "Cerraste la conversación.",
};
const MOTIVOS = { resuelta: "Resuelta", derivada: "Derivada", no_aplica: "No aplica", duplicada: "Duplicada" };

type Accion = keyof typeof ACCIONES;
type Confirmacion = { accion: Accion; revision: string };
type Destino = { id: number; nombre: string; al_tope: boolean };

export type PermisosAcciones = Record<Accion, string | null> & {
  revision: string;
  en_cola: boolean;
  resuelta: string | null;
};

export type ResultadoAccion = { mensaje: string; accion?: Accion };

interface Props {
  ruta: string;
  permisos: PermisosAcciones;
  alResultado: (resultado: ResultadoAccion) => void;
  mostrarFicha: () => void;
  derivacion?: ReactNode;
}

export function AccionesConversacion({ ruta, permisos, alResultado, mostrarFicha, derivacion }: Props) {
  const [confirmacion, setConfirmacion] = useState<Confirmacion | null>(null);
  const id = useId();
  return (
    <div className="chat__acciones" role="group" aria-label="Acciones de conversación">
      {(Object.keys(ACCIONES) as Accion[]).map((accion) => {
        const impedimento = permisos[accion];
        const descripcion = id + accion;
        return (
          <div key={accion}>
            <button type="button" className="boton boton--fantasma" disabled={impedimento !== null}
              aria-describedby={impedimento ? descripcion : undefined}
              onClick={() => setConfirmacion({ accion, revision: permisos.revision })}>
              {ACCIONES[accion]}
            </button>
            {impedimento && <p id={descripcion} className="texto-pequeno texto-suave">{impedimento}</p>}
          </div>
        );
      })}
      {derivacion}
      {confirmacion && (
        <DialogoAccion ruta={ruta} permisos={permisos} confirmacion={confirmacion} alResultado={alResultado}
          mostrarFicha={mostrarFicha} cerrar={() => setConfirmacion(null)} />
      )}
    </div>
  );
}

function DialogoAccion({ ruta, permisos, confirmacion, alResultado, mostrarFicha, cerrar }: Props & {
  confirmacion: Confirmacion;
  cerrar: () => void;
}) {
  const { accion, revision } = confirmacion;
  const dialogo = useRef<HTMLDialogElement>(null);
  const titulo = useId();
  const [destinos, setDestinos] = useState<Destino[] | null>(null);
  const [destino, setDestino] = useState("");
  const [motivo, setMotivo] = useState("");
  const [topeServidor, setTopeServidor] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const alTope = topeServidor || destinos?.some((opcion) => String(opcion.id) === destino && opcion.al_tope);
  const faltaFicha = motivo === "resuelta" ? permisos.resuelta : null;

  useEffect(() => {
    const modal = dialogo.current;
    modal?.showModal();
    return () => modal?.close();
  }, []);

  useEffect(() => {
    if (accion !== "transferir") return;
    const controlador = new AbortController();
    api.get<Destino[]>(ruta + "/destinos", controlador.signal)
      .then((lista) => {
        if (!controlador.signal.aborted) setDestinos(lista);
      })
      .catch((falla: unknown) => {
        if (!controlador.signal.aborted) {
          setDestinos([]);
          setError(falla instanceof ErrorApi ? falla.message : "No se pudieron cargar los operadores.");
        }
      });
    return () => controlador.abort();
  }, [accion, ruta]);

  async function confirmar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (enviando || faltaFicha || (accion === "transferir" && !destino) || (accion === "cerrar" && !motivo)) return;
    setError(null);
    setEnviando(true);
    try {
      if (accion === "transferir") {
        await api.post(ruta + "/transferir", {
          revision,
          destino_id: destino === "cola" ? null : Number(destino),
          motivo,
          confirmar_tope: Boolean(alTope),
        });
      } else {
        await api.post(ruta + "/" + accion, accion === "cerrar" ? { revision, motivo } : { revision });
      }
      alResultado({
        accion,
        mensaje: accion === "transferir" && destino === "cola" ? "Devolviste la conversación a la cola." : MENSAJES[accion],
      });
      cerrar();
    } catch (falla: unknown) {
      if (falla instanceof ErrorApi) {
        if (falla.codigo === "destino_al_tope") {
          setTopeServidor(true);
        } else if ([403, 404, 409].includes(falla.estado)) {
          alResultado({ mensaje: falla.message });
          cerrar();
        } else {
          setError(falla.message);
        }
      } else {
        setError("No se pudo completar la acción.");
      }
    } finally {
      setEnviando(false);
    }
  }

  return (
    <dialog ref={dialogo} className="tarjeta chat__dialogo" aria-labelledby={titulo}
      onCancel={(evento) => { evento.preventDefault(); if (!enviando) cerrar(); }}>
      <h3 id={titulo}>{ACCIONES[accion]} conversación</h3>
      <form onSubmit={(evento) => void confirmar(evento)}>
        {accion === "tomar" && <p>La conversación quedará asignada a tu usuario.</p>}
        {accion === "transferir" && (
          <>
            <label>Destino
              <select value={destino} required disabled={enviando} onChange={(evento) => {
                setDestino(evento.target.value);
                setTopeServidor(false);
              }}>
                <option value="">Selecciona un destino</option>
                {!permisos.en_cola && <option value="cola">Devolver a la cola</option>}
                {destinos?.map((opcion) => <option key={opcion.id} value={opcion.id}>{opcion.nombre}</option>)}
              </select>
            </label>
            {destinos === null && <p role="status">Cargando operadores…</p>}
            <label>Motivo opcional · Nota interna
              <textarea value={motivo} maxLength={2000} disabled={enviando}
                onChange={(evento) => setMotivo(evento.target.value)} />
            </label>
            {alTope && <p className="aviso" role="status">El operador ya alcanzó su tope. Puedes confirmar la transferencia igualmente.</p>}
          </>
        )}
        {accion === "cerrar" && (
          <>
            <label>Motivo de cierre
              <select value={motivo} onChange={(evento) => setMotivo(evento.target.value)} required disabled={enviando}>
                <option value="">Selecciona un motivo</option>
                {Object.entries(MOTIVOS).map(([clave, nombre]) => <option key={clave} value={clave}>{nombre}</option>)}
              </select>
            </label>
            {faltaFicha && (
              <div className="aviso">
                <p>{faltaFicha}</p>
                <button type="button" className="boton boton--fantasma"
                  onClick={() => { cerrar(); mostrarFicha(); }}>Ver ficha</button>
              </div>
            )}
          </>
        )}
        {error && <p className="aviso aviso--critico" role="alert">{error}</p>}
        <div className="chat__acciones">
          <button type="button" className="boton boton--fantasma" onClick={cerrar} disabled={enviando}>Cancelar</button>
          <button type="submit" className="boton boton--primario"
            disabled={enviando || Boolean(faltaFicha) || (accion === "transferir" && !destino) || (accion === "cerrar" && !motivo)}>
            {enviando ? "Guardando…" : "Confirmar " + ACCIONES[accion].toLowerCase()}
          </button>
        </div>
      </form>
    </dialog>
  );
}
