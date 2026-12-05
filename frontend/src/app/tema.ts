// Tema claro u oscuro. Sin elección guardada, sigue al sistema operativo (tokens.css).
import { useCallback, useState } from "react";

export type Tema = "claro" | "oscuro";
const CLAVE = "rumbo.tema";

function temaGuardado(): Tema | null {
  try {
    const valor = window.localStorage.getItem(CLAVE);
    return valor === "claro" || valor === "oscuro" ? valor : null;
  } catch {
    return null; // almacenamiento no disponible (modo privado, políticas del navegador)
  }
}

function temaDelSistema(): Tema {
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro";
}

/** Aplica el tema guardado antes del primer render, para que no parpadee. */
export function aplicarTemaInicial(): void {
  const tema = temaGuardado();
  if (tema) document.documentElement.dataset.tema = tema;
}

export function useTema(): [Tema, () => void] {
  const [tema, setTema] = useState<Tema>(() => temaGuardado() ?? temaDelSistema());
  const alternar = useCallback(() => {
    setTema((actual) => {
      const nuevo: Tema = actual === "claro" ? "oscuro" : "claro";
      document.documentElement.dataset.tema = nuevo;
      try {
        window.localStorage.setItem(CLAVE, nuevo);
      } catch {
        // sin almacenamiento: el cambio dura hasta recargar
      }
      return nuevo;
    });
  }, []);
  return [tema, alternar];
}
