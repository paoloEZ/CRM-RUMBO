// Navegación mínima entre pantallas, sin librería externa: historial del navegador y un contexto.
// Alcanza para las rutas de la demo (documento 04). Si hiciera falta algo más (rutas anidadas,
// carga de datos por ruta), se reemplaza por React Router sin tocar las pantallas.
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type AnchorHTMLAttributes,
  type MouseEvent,
  type ReactNode,
} from "react";

interface ValorRutas {
  /** Ruta actual sin la query, por ejemplo "/bandeja". */
  camino: string;
  /** Parámetros de la query (?vista=cola). */
  parametros: URLSearchParams;
  navegar: (destino: string, opciones?: { reemplazar?: boolean }) => void;
}

const ContextoRutas = createContext<ValorRutas | null>(null);

function ubicacionActual() {
  return { camino: window.location.pathname, busqueda: window.location.search };
}

export function ProveedorRutas({ children }: { children: ReactNode }) {
  const [ubicacion, setUbicacion] = useState(ubicacionActual);

  useEffect(() => {
    const alVolver = () => setUbicacion(ubicacionActual());
    window.addEventListener("popstate", alVolver);
    return () => window.removeEventListener("popstate", alVolver);
  }, []);

  const navegar = useCallback((destino: string, opciones?: { reemplazar?: boolean }) => {
    if (opciones?.reemplazar) window.history.replaceState(null, "", destino);
    else window.history.pushState(null, "", destino);
    setUbicacion(ubicacionActual());
  }, []);

  const valor = useMemo<ValorRutas>(
    () => ({ camino: ubicacion.camino, parametros: new URLSearchParams(ubicacion.busqueda), navegar }),
    [ubicacion, navegar],
  );
  return <ContextoRutas.Provider value={valor}>{children}</ContextoRutas.Provider>;
}

export function useRutas(): ValorRutas {
  const valor = useContext(ContextoRutas);
  if (!valor) throw new Error("useRutas debe usarse dentro de ProveedorRutas");
  return valor;
}

/** Cambia de ruta sin recargar. Respeta Ctrl/Cmd+clic y clic central (abrir en pestaña nueva). */
export function Enlace({ a, children, ...resto }: { a: string; children: ReactNode } & AnchorHTMLAttributes<HTMLAnchorElement>) {
  const { navegar, camino } = useRutas();
  const alHacerClic = (evento: MouseEvent<HTMLAnchorElement>) => {
    if (evento.defaultPrevented || evento.button !== 0 || evento.metaKey || evento.ctrlKey || evento.shiftKey) return;
    evento.preventDefault();
    navegar(a);
  };
  const actual = camino === a || camino.startsWith(`${a}/`);
  return (
    <a href={a} onClick={alHacerClic} aria-current={actual ? "page" : undefined} {...resto}>
      {children}
    </a>
  );
}

/** Redirige al montarse (reemplaza la entrada del historial). */
export function Redirigir({ a }: { a: string }) {
  const { navegar } = useRutas();
  useEffect(() => navegar(a, { reemplazar: true }), [a, navegar]);
  return null;
}

/** Solo acepta destinos internos para el parámetro ?volver= (evita redirigir a otro sitio). */
export function destinoSeguro(valor: string | null, porDefecto: string): string {
  if (!valor || !valor.startsWith("/") || valor.startsWith("//") || valor.startsWith("/login")) return porDefecto;
  return valor;
}
