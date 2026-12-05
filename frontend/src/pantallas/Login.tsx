// P01 · Iniciar sesión (HU-34).
import { useId, useState, type FormEvent } from "react";

import { ErrorApi } from "../api/cliente";
import { destinoSeguro, useRutas } from "../app/rutas";
import { inicioPorRol, useSesion } from "../app/sesion";
import { BotonTema } from "../componentes/BotonTema";
import { Marca } from "../componentes/Marca";

export function Login() {
  const { ingresar } = useSesion();
  const { parametros, navegar } = useRutas();
  const [email, setEmail] = useState("");
  const [contrasena, setContrasena] = useState("");
  const [mostrar, setMostrar] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const idError = useId();

  const alEnviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    if (enviando) return;
    setError(null);
    setEnviando(true);
    try {
      const usuario = await ingresar(email.trim(), contrasena);
      navegar(destinoSeguro(parametros.get("volver"), inicioPorRol(usuario.rol)), { reemplazar: true });
    } catch (e) {
      setError(e instanceof ErrorApi ? e.message : "No se pudo iniciar sesión. Inténtalo de nuevo.");
      setContrasena("");
      setEnviando(false);
    }
  };

  return (
    <main className="login">
      <BotonTema className="login__tema" />
      <section className="tarjeta login__tarjeta" aria-labelledby="titulo-login">
        <header className="login__encabezado">
          <Marca tamano={44} />
          <h1 id="titulo-login" className="texto-titulo">
            Rumbo
          </h1>
          <p className="texto-suave" style={{ margin: 0 }}>
            CRM de Marketing y Telemarketing
          </p>
        </header>

        <form className="login__formulario" onSubmit={alEnviar} noValidate>
          {error && (
            <div id={idError} className="aviso aviso--critico" role="alert">
              {error}
            </div>
          )}

          <label className="campo">
            <span className="campo__etiqueta">Correo</span>
            <input
              className="campo__control"
              type="email"
              name="email"
              autoComplete="username"
              inputMode="email"
              required
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-describedby={error ? idError : undefined}
            />
          </label>

          <label className="campo">
            <span className="campo__etiqueta">Contraseña</span>
            <span className="campo__grupo">
              <input
                className="campo__control"
                type={mostrar ? "text" : "password"}
                name="contrasena"
                autoComplete="current-password"
                required
                value={contrasena}
                onChange={(e) => setContrasena(e.target.value)}
                aria-describedby={error ? idError : undefined}
              />
              <button
                type="button"
                className="boton boton--fantasma campo__accion"
                onClick={() => setMostrar((m) => !m)}
                aria-pressed={mostrar}
              >
                {mostrar ? "Ocultar" : "Mostrar"}
              </button>
            </span>
          </label>

          <button type="submit" className="boton boton--primario boton--ancho" disabled={enviando || !email || !contrasena}>
            {enviando ? "Ingresando…" : "Ingresar"}
          </button>
        </form>
      </section>
    </main>
  );
}
