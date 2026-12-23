import { useRef, useState, type FormEvent } from "react";

import { api, ErrorApi } from "../api/cliente";

function leerImagen(archivo: File): Promise<string> {
  return new Promise((resolver, rechazar) => {
    const lector = new FileReader();
    lector.onerror = () => rechazar(new Error("No se pudo leer la imagen."));
    lector.onload = () => resolver(String(lector.result).split(",", 2)[1]);
    lector.readAsDataURL(archivo);
  });
}

interface Salida {
  estado_entrega: "enviado" | "pendiente" | "fallido";
  error_detalle: string | null;
}

export function Compositor({ id, habilitado, alEnviar }: { id: number; habilitado: boolean; alEnviar: () => void }) {
  const [texto, setTexto] = useState("");
  const [imagen, setImagen] = useState<File | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [fallo, setFallo] = useState<string | null>(null);
  const [reintentar, setReintentar] = useState(false);
  const selector = useRef<HTMLInputElement>(null);
  const limite = imagen ? 1024 : 4096;

  function quitarImagen() {
    setImagen(null);
    if (selector.current) selector.current.value = "";
  }

  function adjuntar(archivo: File | undefined) {
    if (!archivo) return;
    if (!["image/png", "image/jpeg"].includes(archivo.type) || archivo.size === 0 || archivo.size > 5_000_000) {
      quitarImagen();
      setFallo("Elige una imagen PNG o JPEG de hasta 5 MB.");
      return;
    }
    setImagen(archivo);
    setFallo(null);
  }

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (enviando || !habilitado || (!texto.trim() && !imagen) || texto.length > limite) return;
    setEnviando(true);
    setFallo(null);
    setReintentar(false);
    try {
      const cuerpo = imagen
        ? { tipo: "imagen", texto: texto.trim() ? texto : null, imagen_base64: await leerImagen(imagen), imagen_mime: imagen.type }
        : { tipo: "texto", texto };
      const salida = await api.post<Salida>(`/bandeja/conversaciones/${id}/mensajes`, cuerpo);
      if (salida.estado_entrega === "fallido") {
        setFallo(salida.error_detalle ?? "No se pudo entregar el mensaje.");
        setReintentar(true);
      } else {
        if (salida.estado_entrega === "pendiente") {
          setFallo(salida.error_detalle ?? "WhatsApp todavía no confirmó el envío.");
        }
        setTexto("");
        quitarImagen();
      }
      alEnviar();
    } catch (error) {
      if (error instanceof ErrorApi && (error.estado === 0 || error.estado === 500)) {
        setFallo("No se confirmó el envío. Revisa el chat antes de volver a enviar.");
      } else {
        setFallo(error instanceof Error ? error.message : "No se pudo enviar el mensaje.");
      }
      alEnviar();
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form className="chat__compositor" onSubmit={(evento) => void enviar(evento)}>
      {fallo && <p role="alert" className="aviso aviso--critico">{fallo}</p>}
      {habilitado && (
        <fieldset disabled={enviando}>
          <label htmlFor="chat-respuesta">{imagen ? "Texto de la imagen" : "Respuesta"}</label>
          <textarea id="chat-respuesta" rows={3} value={texto} maxLength={limite} aria-describedby="chat-limite"
            onChange={(evento) => {
              setTexto(evento.target.value);
              setReintentar(false);
            }} />
          {texto.length > limite && <p id="chat-limite">Reduce el texto de la imagen a 1024 caracteres.</p>}
          {texto.length <= limite && <span id="chat-limite" className="texto-pequeno texto-suave">{texto.length} / {limite}</span>}
          <div className="chat__adjuntar">
            <label htmlFor="chat-imagen">Adjuntar imagen</label>
            <input ref={selector} id="chat-imagen" type="file" accept="image/png,image/jpeg"
              onChange={(evento) => adjuntar(evento.target.files?.[0])} />
            {imagen && <button type="button" className="boton boton--fantasma" onClick={quitarImagen}>Quitar imagen</button>}
          </div>
          <button type="submit" className="boton boton--primario" disabled={(!texto.trim() && !imagen) || texto.length > limite}>
            {enviando ? "Enviando…" : reintentar ? "Reintentar envío" : "Enviar"}
          </button>
        </fieldset>
      )}
    </form>
  );
}
