import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, EVENTO_SESION_VENCIDA } from "../api/cliente";

export type Rol = "operador" | "administradora" | "admin_tecnico";

export interface Usuario {
  id: number;
  nombre: string;
  email: string;
  rol: Rol;
}

type Estado = { tipo: "cargando" } | { tipo: "anonimo" } | { tipo: "autenticado"; usuario: Usuario };

interface ValorSesion {
  estado: Estado;
  usuario: Usuario | null;
  ingresar: (email: string, contrasena: string) => Promise<Usuario>;
  salir: () => Promise<void>;
}

const ContextoSesion = createContext<ValorSesion | null>(null);

export const NOMBRE_ROL: Record<Rol, string> = {
  operador: "Operador",
  administradora: "Administradora",
  admin_tecnico: "Admin. técnico",
};

/** Pantalla con la que empieza cada rol (documento 04, sección 2.1). */
export function inicioPorRol(rol: Rol): string {
  if (rol === "administradora") return "/supervision";
  if (rol === "admin_tecnico") return "/admin";
  return "/bandeja";
}

export function ProveedorSesion({ children }: { children: ReactNode }) {
  const [estado, setEstado] = useState<Estado>({ tipo: "cargando" });

  useEffect(() => {
    let vigente = true;
    api
      .get<{ usuario: Usuario }>("/auth/yo")
      .then(({ usuario }) => vigente && setEstado({ tipo: "autenticado", usuario }))
      .catch(() => vigente && setEstado({ tipo: "anonimo" }));
    const alVencer = () => setEstado({ tipo: "anonimo" });
    window.addEventListener(EVENTO_SESION_VENCIDA, alVencer);
    return () => {
      vigente = false;
      window.removeEventListener(EVENTO_SESION_VENCIDA, alVencer);
    };
  }, []);

  const ingresar = useCallback(async (email: string, contrasena: string) => {
    const { usuario } = await api.post<{ usuario: Usuario }>("/auth/ingresar", { email, contrasena });
    setEstado({ tipo: "autenticado", usuario });
    return usuario;
  }, []);

  const salir = useCallback(async () => {
    try {
      await api.post("/auth/salir");
    } finally {
      setEstado({ tipo: "anonimo" });
    }
  }, []);

  const valor = useMemo<ValorSesion>(
    () => ({ estado, usuario: estado.tipo === "autenticado" ? estado.usuario : null, ingresar, salir }),
    [estado, ingresar, salir],
  );
  return <ContextoSesion.Provider value={valor}>{children}</ContextoSesion.Provider>;
}

export function useSesion(): ValorSesion {
  const valor = useContext(ContextoSesion);
  if (!valor) throw new Error("useSesion debe usarse dentro de ProveedorSesion");
  return valor;
}
