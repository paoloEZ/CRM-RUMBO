// Pantallas sencillas: carga, en construcción, sin permiso y no encontrada.
import { Enlace } from "../app/rutas";
import { inicioPorRol, useSesion } from "../app/sesion";

export function Cargando() {
  return (
    <div className="pantalla-centrada" role="status" aria-live="polite">
      <p className="texto-suave">Cargando…</p>
    </div>
  );
}

/** Marcador para las pantallas del mapa (documento 04) que todavía no se construyen. */
export function EnConstruccion({ id, titulo, tarea, descripcion }: { id: string; titulo: string; tarea: string; descripcion: string }) {
  const { usuario } = useSesion();
  return (
    <section className="en-construccion">
      <span className="chip">
        {id} · {tarea}
      </span>
      <h1 className="texto-titulo">{titulo}</h1>
      <p className="texto-suave">{descripcion}</p>
      {usuario && (
        <p className="texto-pequeno texto-suave">
          Sesión iniciada como {usuario.nombre} ({usuario.email}).
        </p>
      )}
    </section>
  );
}

export function SinPermiso() {
  const { usuario } = useSesion();
  return (
    <section className="en-construccion">
      <h1 className="texto-titulo">No tienes acceso a esta sección</h1>
      <p className="texto-suave">Si crees que deberías tenerlo, pídeselo a una administradora.</p>
      {usuario && <Enlace a={inicioPorRol(usuario.rol)}>Volver al inicio</Enlace>}
    </section>
  );
}

export function NoEncontrada() {
  const { usuario } = useSesion();
  return (
    <section className="en-construccion">
      <h1 className="texto-titulo">Esta página no existe</h1>
      <Enlace a={usuario ? inicioPorRol(usuario.rol) : "/login"}>Volver al inicio</Enlace>
    </section>
  );
}
