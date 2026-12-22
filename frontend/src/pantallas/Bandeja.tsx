import { useEffect, useRef, useState } from "react";

import { api, ErrorApi } from "../api/cliente";

interface Conversacion {
  id: number;
  contacto: string | null;
  linea: string;
  sede: string | null;
  estado: "asignada" | "en_atencion" | "esperando_prospecto";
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
};

const TIPOS: Record<string, string> = {
  imagen: "Imagen",
  audio: "Audio",
  video: "Video",
  documento: "Documento",
  ubicacion: "Ubicación",
  sticker: "Sticker",
};

function leerAviso(datos: string): Aviso | "sincronizar" | null {
  try {
    const aviso = JSON.parse(datos) as { tipo?: unknown } | null;
    const tipo = aviso?.tipo;
    if (tipo === "sincronizar") return tipo;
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
  const [filas, setFilas] = useState<Conversacion[] | null>(null);
  const [avisoConexion, setAvisoConexion] = useState(false);
  const [avisos, setAvisos] = useState<Aviso[]>([]);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [sonido, setSonido] = useState(false);
  const audio = useRef<AudioContext | null>(null);
  const sonidoVigente = useRef(false);

  useEffect(() => {
    const controlador = new AbortController();
    api.get<Conversacion[]>("/bandeja/conversaciones", controlador.signal)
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
        if (tipo === "sincronizar") return;
        setAvisos((anteriores) => [tipo, ...anteriores.filter((aviso) => aviso !== tipo)]);
        if (tipo === "asignacion" && sonidoVigente.current) sonar(audio.current);
      };
      conexion.onclose = () => {
        if (!vigente) return;
        setAvisoConexion(false);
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

      {error && <p className="aviso aviso--critico" role="alert">{error}</p>}
      {filas === null && !error && <p className="texto-suave">Cargando conversaciones…</p>}
      {filas?.length === 0 && <p className="texto-suave">No tienes conversaciones abiertas asignadas.</p>}
      {filas && filas.length > 0 && (
        <ul className="bandeja__lista" aria-label="Conversaciones asignadas">
          {filas.map((fila) => (
            <li className="tarjeta bandeja__fila" key={fila.id}>
              <div className="bandeja__fila-encabezado">
                <strong>{fila.contacto ?? "Contacto sin nombre"}</strong>
                <span className="texto-pequeno texto-suave">{ESTADOS[fila.estado]}</span>
              </div>
              <span className="texto-pequeno texto-suave">{fila.linea}{fila.sede ? ` · ${fila.sede}` : ""}</span>
              {fila.ultimo_tipo && <p>{fila.ultimo_texto || TIPOS[fila.ultimo_tipo] || "Mensaje"}</p>}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
