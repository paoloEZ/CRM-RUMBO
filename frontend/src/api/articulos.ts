import { api } from "./cliente";

export const TIPOS_ARTICULO = {
  ficha_carrera: "Ficha de carrera",
  promocion: "Promoción",
  sede: "Sede",
  guion: "Guion",
  procedimiento: "Procedimiento",
};

export interface DatosArticulo {
  tipo: keyof typeof TIPOS_ARTICULO;
  titulo: string;
  contenido: string;
  atajo: string | null;
  sede_id: number | null;
  carrera_id: number | null;
  vigente_desde: string;
  vigente_hasta: string | null;
}

export interface Articulo extends DatosArticulo {
  id: number;
  version_id: number;
  estado: "borrador" | "publicado" | "archivado";
  vigente: boolean;
  editable: boolean;
}

interface Opcion {
  id: number;
  nombre: string;
}

export interface CatalogosArticulos {
  sedes: Opcion[];
  carreras: Opcion[];
}

export const RUTA_ARTICULOS = "/repositorio/articulos";

export function catalogosArticulos(signal?: AbortSignal) {
  return api.get<CatalogosArticulos>("/repositorio/catalogos", signal);
}

export function buscarArticulos(
  palabra: string, sede: string, carrera: string, gestion: boolean, pagina: number, signal: AbortSignal,
) {
  const consulta = new URLSearchParams({ palabra, gestion: String(gestion), pagina: String(pagina) });
  if (sede) consulta.set("sede_id", sede);
  if (carrera) consulta.set("carrera_id", carrera);
  return api.get<{ articulos: Articulo[]; hay_mas: boolean }>(`${RUTA_ARTICULOS}?${consulta}`, signal);
}
