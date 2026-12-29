import { useEffect, useRef, useState } from "react";

import { api, ErrorApi } from "../api/cliente";

const ESTADOS = { disponible: "Disponible", pausa: "En pausa", desconectado: "Desconectado" } as const;
type Estado = keyof typeof ESTADOS;
type Disponibilidad = { estado: Estado };
const INTERVALO_SENAL_MS = 45_000;
const RUTA = "/bandeja/disponibilidad";

export function DisponibilidadOperador() {
  const [estado, setEstado] = useState<Estado | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorSenal, setErrorSenal] = useState(false);
  const version = useRef(0);
  const cambiando = useRef(false);

  useEffect(() => {
    let vigente = true;
    let enviando = false;
    async function enviarSenal() {
      if (enviando || cambiando.current) return;
      enviando = true;
      const versionInicial = version.current;
      try {
        const datos = await api.post<Disponibilidad | null>(RUTA + "/senal");
        if (vigente && versionInicial === version.current) {
          setEstado(datos?.estado ?? null);
          setErrorSenal(false);
        }
      } catch {
        if (vigente && versionInicial === version.current) setErrorSenal(true);
      } finally {
        enviando = false;
      }
    }
    const alVolver = () => { if (!document.hidden) void enviarSenal(); };
    void enviarSenal();
    const pulso = window.setInterval(() => void enviarSenal(), INTERVALO_SENAL_MS);
    window.addEventListener("online", alVolver);
    document.addEventListener("visibilitychange", alVolver);
    return () => {
      vigente = false;
      window.clearInterval(pulso);
      window.removeEventListener("online", alVolver);
      document.removeEventListener("visibilitychange", alVolver);
    };
  }, []);

  async function cambiar(nuevo: Estado) {
    version.current += 1;
    cambiando.current = true;
    setGuardando(true);
    setError(null);
    try {
      const datos = await api.post<Disponibilidad>(RUTA, { estado: nuevo });
      setEstado(datos.estado);
      setErrorSenal(false);
    } catch (falla: unknown) {
      setError(falla instanceof ErrorApi ? falla.message : "No se pudo cambiar tu estado.");
    } finally {
      cambiando.current = false;
      setGuardando(false);
    }
  }

  if (estado === null && !errorSenal) return null;
  return (
    <div className="barra__disponibilidad">
      {estado !== null && (
        <label className="texto-pequeno">
          Disponibilidad
          <select value={estado} disabled={guardando} onChange={(evento) => void cambiar(evento.target.value as Estado)}>
            {Object.entries(ESTADOS).map(([clave, nombre]) => <option key={clave} value={clave}>{nombre}</option>)}
          </select>
        </label>
      )}
      {error && <span className="texto-pequeno" role="alert">{error}</span>}
      {errorSenal && <span className="texto-pequeno" role="status">Sin señal de sesión</span>}
    </div>
  );
}
