// Cliente de la API del backend. Todas las llamadas pasan por /api (Vite las reenvía al backend)
// y llevan la cookie de sesión. Los errores llegan como ErrorApi con un mensaje para mostrar.

export class ErrorApi extends Error {
  readonly estado: number;
  readonly idSolicitud: string | null;
  readonly codigo: string | null;

  constructor(mensaje: string, estado: number, idSolicitud: string | null = null, codigo: string | null = null) {
    super(mensaje);
    this.name = "ErrorApi";
    this.estado = estado;
    this.idSolicitud = idSolicitud;
    this.codigo = codigo;
  }
}

/** Se emite cuando el backend responde 401: la sesión venció o la cerraron. */
export const EVENTO_SESION_VENCIDA = "rumbo:sesion-vencida";

const MENSAJES: Record<number, string> = {
  0: "No hay conexión con el servidor. Revisa tu red e inténtalo de nuevo.",
  401: "Inicia sesión para continuar.",
  403: "No tienes permiso para esta acción.",
  404: "No se encontró lo que buscabas.",
  422: "Revisa los datos ingresados.",
  429: "Demasiados intentos. Espera unos minutos e inténtalo de nuevo.",
  500: "Ocurrió un error en el servidor.",
};

function errorPara(estado: number, cuerpo: unknown, idSolicitud: string | null): ErrorApi {
  if (cuerpo && typeof cuerpo === "object") {
    const datos = cuerpo as { detail?: unknown; error?: unknown };
    if (typeof datos.detail === "string") return new ErrorApi(datos.detail, estado, idSolicitud);
    if (datos.detail && typeof datos.detail === "object") {
      const { mensaje, codigo } = datos.detail as { mensaje?: unknown; codigo?: unknown };
      if (typeof mensaje === "string" && typeof codigo === "string") {
        return new ErrorApi(mensaje, estado, idSolicitud, codigo);
      }
    }
    if (typeof datos.error === "string") return new ErrorApi(datos.error, estado, idSolicitud);
  }
  const mensaje = MENSAJES[estado] ?? (estado >= 500 ? MENSAJES[500] : "No se pudo completar la acción.");
  return new ErrorApi(mensaje, estado, idSolicitud);
}

async function solicitar<T>(metodo: string, ruta: string, cuerpo?: unknown, signal?: AbortSignal): Promise<T> {
  let respuesta: Response;
  const archivo = cuerpo instanceof Blob;
  try {
    respuesta = await fetch(`/api${ruta}`, {
      method: metodo,
      credentials: "same-origin",
      signal,
      headers: archivo || cuerpo === undefined ? undefined : { "Content-Type": "application/json" },
      body: archivo ? cuerpo : JSON.stringify(cuerpo),
    });
  } catch {
    throw new ErrorApi(MENSAJES[0], 0);
  }

  if (respuesta.status === 204) return undefined as T;
  const datos: unknown = await respuesta.json().catch(() => null);

  signal?.throwIfAborted();

  if (!respuesta.ok) {
    if (respuesta.status === 401) window.dispatchEvent(new Event(EVENTO_SESION_VENCIDA));
    const idSolicitud = respuesta.headers.get("x-request-id");
    throw errorPara(respuesta.status, datos, idSolicitud);
  }
  return datos as T;
}

export const api = {
  get: <T>(ruta: string, signal?: AbortSignal) => solicitar<T>("GET", ruta, undefined, signal),
  post: <T>(ruta: string, cuerpo?: unknown) => solicitar<T>("POST", ruta, cuerpo),
  patch: <T>(ruta: string, cuerpo: unknown) => solicitar<T>("PATCH", ruta, cuerpo),
  eliminar: (ruta: string) => solicitar<void>("DELETE", ruta),
  subir: <T>(ruta: string, archivo: File) => solicitar<T>("POST", ruta, archivo),
};
