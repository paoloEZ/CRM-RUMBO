import { useEffect, useRef, useState } from "react";

import { api, ErrorApi } from "../api/cliente";
import { useSesion } from "../app/sesion";
import type { ResultadoAccion } from "./AccionesConversacion";
import { ChatConversacion } from "./ChatConversacion";
import { ETAPAS, minutosRestantes, tiempoDeEspera, useReloj } from "./datosBandeja";

interface Conversacion {
  id: number;
  contacto: string | null;
  telefono: string | null;
  linea: string;
  linea_id: number;
  sede: string | null;
  estado: "asignada" | "en_atencion" | "esperando_prospecto" | "en_cola";
  propia: boolean;
  etapa: string | null;
  espera_desde: string | null;
  primera_respuesta_vence_en: string | null;
  ventana_vence_en: string | null;
  ultimo_texto: string | null;
  ultimo_tipo: string | null;
}

const AVISOS = {
  mensaje_nuevo: "Nuevo mensaje.",
  asignacion: "Nueva conversación asignada.",
  reasignacion: "Cambió la asignación de una conversación.",
  cierre: "Se cerró una conversación.",
} as const;

type Aviso = keyof typeof AVISOS;

const ESTADOS: Record<Conversacion["estado"], string> = {
  asignada: "Por responder",
  en_atencion: "En atención",
  esperando_prospecto: "Esperando al prospecto",
  en_cola: "En cola",
};

const TIPOS: Record<string, string> = {
  imagen: "Imagen",
  audio: "Audio",
  video: "Video",
  documento: "Documento",
  ubicacion: "Ubicación",
  sticker: "Sticker",
};

const PESTANAS = {
  respuesta: "Me deben respuesta",
  espera: "Esperando al prospecto",
  cola: "Cola",
  otras: "Otras asignadas",
} as const;
type Pestana = keyof typeof PESTANAS;

function corresponde(fila: Conversacion, pestana: Pestana, administradora: boolean) {
  if (pestana === "cola") return fila.estado === "en_cola" || (!administradora && !fila.propia);
  if (pestana === "otras") return !fila.propia && fila.estado !== "en_cola";
  if (!fila.propia) return false;
  if (pestana === "espera") return fila.estado === "esperando_prospecto";
  return fila.estado === "asignada" || fila.estado === "en_atencion";
}

function leerAviso(datos: string): Aviso | "sincronizar" | "chat_actualizado" | "bandeja_actualizada" | null {
  try {
    const aviso = JSON.parse(datos) as { tipo?: unknown } | null;
    const tipo = aviso?.tipo;
    if (tipo === "sincronizar" || tipo === "chat_actualizado" || tipo === "bandeja_actualizada") return tipo;
    return typeof tipo === "string" && Object.hasOwn(AVISOS, tipo) ? (tipo as Aviso) : null;
  } catch {
    return null;
  }
}

function sonar(audio: AudioContext | null) {
  if (audio?.state !== "running") return;
  const tono = audio.createOscillator();
  const volumen = audio.createGain();
  tono.frequency.value = 620;
  volumen.gain.value = 0.08;
  tono.connect(volumen).connect(audio.destination);
  tono.start();
  tono.stop(audio.currentTime + 0.15);
}

export function Bandeja() {
  const { usuario } = useSesion();
  const administradora = usuario?.rol === "administradora";
  const [filas, setFilas] = useState<Conversacion[] | null>(null);
  const [chatAbierto, setChatAbierto] = useState<number | null>(null);
  const [avisoConexion, setAvisoConexion] = useState(false);
  const [avisos, setAvisos] = useState<Aviso[]>([]);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [resultado, setResultado] = useState<ResultadoAccion | null>(null);
  const [sonido, setSonido] = useState(false);
  const [pestana, setPestana] = useState<Pestana>("respuesta");
  const [linea, setLinea] = useState("");
  const [etapa, setEtapa] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const ahora = useReloj(15_000);
  const audio = useRef<AudioContext | null>(null);
  const sonidoVigente = useRef(false);

  useEffect(() => {
    const controlador = new AbortController();
    api.get<Conversacion[]>("/bandeja/conversaciones?incluir_cola=true&incluir_ajenas=true", controlador.signal)
      .then((nuevas) => {
        if (controlador.signal.aborted) return;
        setFilas(nuevas);
        setError(null);
      })
      .catch((falla: unknown) => {
        if (controlador.signal.aborted) return;
        setError(falla instanceof ErrorApi ? falla.message : "No se pudo actualizar la bandeja.");
      });
    return () => controlador.abort();
  }, [revision]);

  useEffect(() => {
    if (chatAbierto === null || filas === null || filas.some((fila) => fila.id === chatAbierto)) return;
    setChatAbierto(null);
    setResultado((anterior) => anterior ?? { mensaje: "La conversación ya no está disponible en tu bandeja." });
  }, [filas, chatAbierto]);

  useEffect(() => {
    let vigente = true;
    let conexion: WebSocket | undefined;
    let reintento: number | undefined;
    let demora = 1000;
    const url = new URL("/ws", window.location.href);
    url.protocol = url.protocol === "https:" ? "wss:" : "ws:";

    function conectar() {
      if (!vigente) return;
      conexion = new WebSocket(url);
      conexion.onopen = () => {
        if (!vigente) return;
        demora = 1000;
        setAvisoConexion(true);
        setRevision((r) => r + 1);
      };
      conexion.onmessage = (evento: MessageEvent<string>) => {
        if (!vigente || typeof evento.data !== "string") return;
        const tipo = leerAviso(evento.data);
        if (!tipo) return;
        setRevision((r) => r + 1);
        if (tipo === "sincronizar" || tipo === "chat_actualizado" || tipo === "bandeja_actualizada") return;
        setAvisos((anteriores) => [tipo, ...anteriores.filter((aviso) => aviso !== tipo)]);
        if (tipo === "asignacion" && sonidoVigente.current) sonar(audio.current);
      };
      conexion.onclose = async (cierre) => {
        if (!vigente) return;
        setAvisoConexion(false);
        if (cierre.code === 1008) {
          try {
            // El socket puede vencer antes que una cookie renovada por la API.
            await api.get("/auth/yo");
          } catch (falla) {
            if (falla instanceof ErrorApi && falla.estado === 401) return;
          }
        }
        if (!vigente) return;
        setRevision((r) => r + 1);
        reintento = window.setTimeout(conectar, demora);
        demora = Math.min(demora * 2, 8000);
      };
    }

    conectar();
    return () => {
      vigente = false;
      window.clearTimeout(reintento);
      conexion?.close();
      sonidoVigente.current = false;
      if (audio.current) void audio.current.close().catch(() => undefined);
      audio.current = null;
    };
  }, []);

  useEffect(() => {
    const refrescar = () => setRevision((r) => r + 1);
    window.addEventListener("focus", refrescar);
    // Refresca también las entradas de cola y los vencimientos de los temporizadores.
    const periodo = pestana === "cola" || pestana === "otras" ? window.setInterval(refrescar, 15_000) : undefined;
    return () => {
      window.removeEventListener("focus", refrescar);
      window.clearInterval(periodo);
    };
  }, [pestana]);

  const textoBuscado = busqueda.trim().toLocaleLowerCase("es");
  const lineas = new Map(filas?.map((fila) => [fila.linea_id, fila.linea]));
  const visibles = filas?.filter((fila) =>
    corresponde(fila, pestana, administradora) && (!linea || String(fila.linea_id) === linea)
    && (etapa === "" || (fila.etapa ?? "sin_lead") === etapa)
    && (!textoBuscado || [fila.contacto, fila.telefono, fila.ultimo_texto].some(
      (valor) => valor?.toLocaleLowerCase("es").includes(textoBuscado),
    )),
  );

  function alResultado(nuevo: ResultadoAccion) {
    setResultado(nuevo);
    if (nuevo.accion === "tomar") {
      const fila = filas?.find((conversacion) => conversacion.id === chatAbierto);
      setPestana(fila?.estado === "esperando_prospecto" ? "espera" : "respuesta");
    }
    if (nuevo.accion === "cerrar" || nuevo.accion === "transferir") setChatAbierto(null);
    setRevision((r) => r + 1);
  }

  async function cambiarSonido(activo: boolean) {
    sonidoVigente.current = activo;
    setSonido(activo);
    if (!activo) return;
    try {
      audio.current ??= new AudioContext();
      await audio.current.resume();
    } catch {
      sonidoVigente.current = false;
      setSonido(false);
    }
  }

  return (
    <section className="bandeja" aria-labelledby="titulo-bandeja">
      <header className="bandeja__encabezado">
        <div>
          <h1 id="titulo-bandeja" className="texto-titulo">Bandeja</h1>
          <p role="status" className="texto-pequeno texto-suave">
            {avisoConexion ? "En vivo" : "Conectando avisos…"}
          </p>
        </div>
        <label className="bandeja__sonido">
          <input
            type="checkbox"
            checked={sonido}
            onChange={(evento) => void cambiarSonido(evento.target.checked)}
          />
          Sonido de asignaciones
        </label>
      </header>

      <div aria-live="polite" aria-atomic="true">
        {avisos.length > 0 && (
          <ul className="bandeja__avisos">{avisos.map((tipo) => <li key={tipo}>{AVISOS[tipo]}</li>)}</ul>
        )}
      </div>
      {resultado && (
        <p className={resultado.accion ? "aviso" : "aviso aviso--critico"} role={resultado.accion ? "status" : "alert"}>
          {resultado.mensaje}
        </p>
      )}

      <div className="bandeja__cuerpo">
        <div className="bandeja__conversaciones">
          {error && <p className="aviso aviso--critico" role="alert">{error}</p>}
          {filas === null && !error && <p className="texto-suave">Cargando conversaciones…</p>}
          <div className="bandeja__pestanas" role="group" aria-label="Vistas de la bandeja">
            {(Object.keys(PESTANAS) as Pestana[]).filter((clave) => administradora || clave !== "otras").map((clave) => (
              <button key={clave} type="button" aria-pressed={pestana === clave} onClick={() => {
                setPestana(clave);
                if (clave === "cola" || clave === "otras") setRevision((r) => r + 1);
              }}>
                {PESTANAS[clave]} <span>{filas?.filter((fila) => corresponde(fila, clave, administradora)).length ?? "…"}</span>
              </button>
            ))}
          </div>
          <div role="group" aria-label="Filtros" className="bandeja__filtros">
            <label>Buscar<input type="search" value={busqueda} placeholder="Contacto o mensaje"
              onChange={(evento) => setBusqueda(evento.target.value)} /></label>
            <label>Línea<select value={linea} onChange={(evento) => setLinea(evento.target.value)}>
              <option value="">Todas</option>
              {[...lineas].map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
            </select></label>
            <label>Etapa<select value={etapa} onChange={(evento) => setEtapa(evento.target.value)}>
              <option value="">Todas</option>
              <option value="sin_lead">Sin lead vigente</option>
              {Object.entries(ETAPAS).map(([id, nombre]) => <option key={id} value={id}>{nombre}</option>)}
            </select></label>
          </div>
          {visibles?.length === 0 && <p className="texto-suave">No hay conversaciones para esta vista.</p>}
          {visibles && visibles.length > 0 && (
            <ul className="bandeja__lista" aria-label={PESTANAS[pestana]}>
              {visibles.map((fila) => (
                <li className="tarjeta bandeja__fila" key={fila.id}>
                  <button type="button" className="bandeja__abrir" aria-pressed={fila.id === chatAbierto}
                    onClick={() => { setResultado(null); setChatAbierto(fila.id); }}>
                    <span className="bandeja__fila-encabezado">
                      <strong>{fila.contacto || fila.telefono || "Contacto sin nombre"}</strong>
                      <span className="texto-pequeno texto-suave">{ESTADOS[fila.estado]}</span>
                    </span>
                    <span className="texto-pequeno texto-suave">{fila.linea}{fila.sede ? ` · ${fila.sede}` : ""}</span>
                    {fila.ultimo_tipo && <span>{fila.ultimo_texto || TIPOS[fila.ultimo_tipo] || "Mensaje"}</span>}
                    <span className="texto-pequeno texto-suave">
                      {fila.etapa ? ETAPAS[fila.etapa] : "Sin lead vigente"}
                      {fila.espera_desde && ` · ${tiempoDeEspera(fila.espera_desde, ahora)} de espera`}
                    </span>
                    <Vencimientos fila={fila} ahora={ahora} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        {chatAbierto === null
          ? <p className="texto-suave">Selecciona una conversación para abrir el chat.</p>
          : <ChatConversacion key={chatAbierto} id={chatAbierto} revision={revision}
              actualizar={() => setRevision((r) => r + 1)} alResultado={alResultado} />}
      </div>
    </section>
  );
}

function Vencimientos({ fila, ahora }: { fila: Conversacion; ahora: number }) {
  const plazo = minutosRestantes(fila.primera_respuesta_vence_en, ahora);
  const ventana = minutosRestantes(fila.ventana_vence_en, ahora);
  return <>
    {plazo !== null && <span className="bandeja__plazo texto-pequeno">
      {plazo > 0 ? `Primera respuesta en ${plazo} min` : "Primera respuesta vencida"}
    </span>}
    {ventana !== null && ventana <= 120 && <span className="bandeja__plazo texto-pequeno">
      {ventana > 0 ? `WhatsApp vence en ${ventana} min` : "Ventana de WhatsApp vencida"}
    </span>}
  </>;
}
