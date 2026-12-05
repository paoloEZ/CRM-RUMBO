import type { ReactNode } from "react";

import { BarraSuperior } from "../componentes/BarraSuperior";
import { Login } from "../pantallas/Login";
import { Cargando, EnConstruccion, NoEncontrada, SinPermiso } from "../pantallas/Simples";
import { ProveedorRutas, Redirigir, useRutas } from "./rutas";
import { inicioPorRol, ProveedorSesion, useSesion, type Rol } from "./sesion";

const TODOS: Rol[] = ["operador", "administradora", "admin_tecnico"];

/** Rutas de la aplicación (documento 04, mapa de pantallas). Cada tarea reemplaza su marcador. */
const RUTAS: { camino: string; roles: Rol[]; pantalla: () => ReactNode }[] = [
  {
    camino: "/bandeja",
    roles: ["operador", "administradora"],
    pantalla: () => (
      <EnConstruccion id="P02" titulo="Bandeja" tarea="T-18" descripcion="Lista de conversaciones, chat y ficha del contacto." />
    ),
  },
  {
    camino: "/supervision",
    roles: ["administradora"],
    pantalla: () => (
      <EnConstruccion id="P06" titulo="Tablero en vivo" tarea="T-24" descripcion="Cola, tiempos de respuesta y carga por equipo de sede." />
    ),
  },
  {
    camino: "/contactos",
    roles: ["operador", "administradora"],
    pantalla: () => <EnConstruccion id="P04" titulo="Contactos" tarea="T-19" descripcion="Buscador de contactos y la base de mis sedes." />,
  },
  {
    camino: "/repositorio",
    roles: TODOS,
    pantalla: () => <EnConstruccion id="P07" titulo="Repositorio" tarea="T-21" descripcion="Artículos y atajos para responder." />,
  },
  {
    camino: "/importaciones",
    roles: ["administradora"],
    pantalla: () => (
      <EnConstruccion id="P09" titulo="Importaciones" tarea="T-10" descripcion="Carga de bases de contactos y del informe de inscritos." />
    ),
  },
  {
    camino: "/reportes",
    roles: ["administradora"],
    pantalla: () => (
      <EnConstruccion id="P10" titulo="Reportes" tarea="T-23" descripcion="Informe diario, consolidado, embudo y perfil del prospecto." />
    ),
  },
  {
    camino: "/admin",
    roles: ["administradora", "admin_tecnico"],
    pantalla: () => (
      <EnConstruccion id="P12" titulo="Administración" tarea="T-30" descripcion="Usuarios, equipos por sede, líneas, catálogos y parámetros." />
    ),
  },
];

function Contenido() {
  const { estado, usuario } = useSesion();
  const { camino } = useRutas();

  if (estado.tipo === "cargando") return <Cargando />;

  if (!usuario) {
    if (camino === "/login") return <Login />;
    const volver = camino === "/" ? "" : `?volver=${encodeURIComponent(camino + window.location.search)}`;
    return <Redirigir a={`/login${volver}`} />;
  }

  if (camino === "/" || camino === "/login") return <Redirigir a={inicioPorRol(usuario.rol)} />;

  const ruta = RUTAS.find((r) => camino === r.camino || camino.startsWith(`${r.camino}/`));
  const pantalla = !ruta ? <NoEncontrada /> : ruta.roles.includes(usuario.rol) ? ruta.pantalla() : <SinPermiso />;

  return (
    <div className="app">
      <BarraSuperior />
      <main className="app__contenido">{pantalla}</main>
    </div>
  );
}

export function App() {
  return (
    <ProveedorRutas>
      <ProveedorSesion>
        <Contenido />
      </ProveedorSesion>
    </ProveedorRutas>
  );
}
