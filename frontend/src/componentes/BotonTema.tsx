import { useTema } from "../app/tema";

export function BotonTema({ className = "" }: { className?: string }) {
  const [tema, alternar] = useTema();
  const siguiente = tema === "claro" ? "oscuro" : "claro";
  return (
    <button type="button" className={`boton boton--fantasma ${className}`} onClick={alternar} title={`Cambiar a tema ${siguiente}`}>
      <span aria-hidden="true">{tema === "claro" ? "☾" : "☀"}</span>
      <span className="visualmente-oculto">Cambiar a tema {siguiente}</span>
    </button>
  );
}
