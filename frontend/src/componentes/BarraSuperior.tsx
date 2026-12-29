import { useState } from "react";

import { Enlace, useRutas } from "../app/rutas";
import { inicioPorRol, NOMBRE_ROL, useSesion, type Rol } from "../app/sesion";
import { BotonTema } from "./BotonTema";
import { DisponibilidadOperador } from "./DisponibilidadOperador";
import { Marca } from "./Marca";

/** Secciones del menú y quién las ve (documento 04, mapa de pantallas). */
export const SECCIONES: { a: string; texto: string; roles: Rol[] }[] = [
  { a: "/bandeja", texto: "Bandeja", roles: ["operador", "administradora"] },
  { a: "/supervision", texto: "Supervisión", roles: ["administradora"] },
  { a: "/contactos", texto: "Contactos", roles: ["operador", "administradora"] },
  { a: "/repositorio", texto: "Repositorio", roles: ["operador", "administradora", "admin_tecnico"] },
  { a: "/importaciones", texto: "Importaciones", roles: ["administradora"] },
  { a: "/reportes", texto: "Reportes", roles: ["administradora"] },
  { a: "/admin", texto: "Administración", roles: ["administradora", "admin_tecnico"] },
];

export function BarraSuperior() {
  const { usuario, salir } = useSesion();
  const { navegar } = useRutas();
  const [saliendo, setSaliendo] = useState(false);
  if (!usuario) return null;

  const alSalir = async () => {
    setSaliendo(true);
    await salir();
    navegar("/login", { reemplazar: true });
  };

  return (
    <header className="barra">
      <Enlace a={inicioPorRol(usuario.rol)} className="barra__marca" aria-current={undefined}>
        <Marca />
        <span>Rumbo</span>
      </Enlace>
      <nav className="barra__navegacion" aria-label="Secciones">
        {SECCIONES.filter((s) => s.roles.includes(usuario.rol)).map((s) => (
          <Enlace key={s.a} a={s.a} className="barra__enlace">
            {s.texto}
          </Enlace>
        ))}
      </nav>
      <div className="barra__usuario">
        {usuario.rol !== "admin_tecnico" && <DisponibilidadOperador key={usuario.id} />}
        <BotonTema />
        <span className="barra__nombre">
          <span>{usuario.nombre}</span>
          <span className="texto-suave texto-pequeno">{NOMBRE_ROL[usuario.rol]}</span>
        </span>
        <button type="button" className="boton" onClick={alSalir} disabled={saliendo}>
          {saliendo ? "Saliendo…" : "Salir"}
        </button>
      </div>
    </header>
  );
}
