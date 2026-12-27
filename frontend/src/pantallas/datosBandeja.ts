import { useEffect, useState } from "react";

export const ETAPAS: Record<string, string> = {
  nuevo: "Nuevo",
  calificado: "Calificado",
  informado: "Informado",
  en_seguimiento: "En seguimiento",
  derivado: "Derivado",
  inscrito: "Inscrito",
  perdido: "Perdido",
  en_espera: "En espera",
};

export const formatoFecha = new Intl.DateTimeFormat("es-BO", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/La_Paz",
});

export function useReloj(intervalo: number) {
  const [ahora, setAhora] = useState(Date.now);
  useEffect(() => {
    const actualizar = () => setAhora(Date.now());
    const reloj = window.setInterval(actualizar, intervalo);
    window.addEventListener("focus", actualizar);
    return () => {
      window.clearInterval(reloj);
      window.removeEventListener("focus", actualizar);
    };
  }, [intervalo]);
  return ahora;
}

export function minutosRestantes(fecha: string | null, ahora: number) {
  return fecha === null ? null : Math.ceil((Date.parse(fecha) - ahora) / 60_000);
}

export function tiempoDeEspera(fecha: string, ahora: number) {
  const minutos = Math.max(0, Math.floor((ahora - Date.parse(fecha)) / 60_000));
  return minutos < 60 ? `${minutos} min` : `${Math.floor(minutos / 60)} h ${minutos % 60} min`;
}
