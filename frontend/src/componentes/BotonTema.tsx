import { useTema } from "../app/tema";

/** Íconos dibujados en SVG: no dependen de que la tipografía tenga el símbolo. */
function Luna() {
  return (
    <svg className="icono" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" fill="currentColor" />
    </svg>
  );
}

function Sol() {
  return (
    <svg className="icono" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <circle cx="12" cy="12" r="4.5" fill="currentColor" />
      <g stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8" />
      </g>
    </svg>
  );
}

export function BotonTema({ className = "" }: { className?: string }) {
  const [tema, alternar] = useTema();
  const siguiente = tema === "claro" ? "oscuro" : "claro";
  return (
    <button type="button" className={`boton boton--fantasma ${className}`} onClick={alternar} title={`Cambiar a tema ${siguiente}`}>
      {tema === "claro" ? <Luna /> : <Sol />}
      <span className="visualmente-oculto">Cambiar a tema {siguiente}</span>
    </button>
  );
}
