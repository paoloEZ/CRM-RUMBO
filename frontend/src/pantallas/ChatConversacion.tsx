import { useEffect, useRef, useState } from "react";

import { api, ErrorApi } from "../api/cliente";
import { AccionesConversacion, type PermisosAcciones, type ResultadoAccion } from "./AccionesConversacion";
import { Compositor } from "./Compositor";
import { ETAPAS, formatoFecha, minutosRestantes, useReloj } from "./datosBandeja";

interface Mensaje {
  id: number;
  direccion: "entrante" | "saliente" | "interna";
  autor_tipo: "prospecto" | "operador" | "ia" | "sistema" | "app";
  autor: string | null;
  tipo: string;
  texto: string | null;
  estado_entrega: "recibido" | "pendiente" | "enviado" | "entregado" | "leido" | "fallido";
  creado_en: string;
  error_detalle: string | null;
}

interface Anterior {
  id: number;
  linea: string;
  operador: string | null;
  abierta_en: string;
  motivo_cierre: string | null;
}

interface Detalle {
  contacto: string | null;
  linea: string;
  operador: string | null;
  lectura: boolean;
  lectura_motivo: string | null;
  acciones: PermisosAcciones | null;
  ventana_vence_en: string | null;
  primera_respuesta_vence_en: string | null;
  mensajes: Mensaje[];
  hay_anteriores: boolean;
  ficha: {
    telefono: string | null;
    email: string | null;
    tipo_contacto: string;
    tutor: string | null;
    periodo: string | null;
    etapa: string | null;
    carrera: string | null;
    sede_lead: string | null;
    anteriores: Anterior[];
  };
}

const AUTORES: Record<Mensaje["autor_tipo"], string> = {
  prospecto: "Prospecto",
  operador: "Operador",
  ia: "IA",
  sistema: "Sistema",
  app: "Respondido desde WhatsApp Business",
};

const ENTREGA: Record<Mensaje["estado_entrega"], string> = {
  recibido: "Recibido",
  pendiente: "Pendiente",
  enviado: "Enviado",
  entregado: "Entregado",
  leido: "Leído",
  fallido: "Fallido",
};

const MOTIVOS: Record<string, string> = {
  resuelta: "Resuelta",
  derivada: "Derivada",
  sin_respuesta: "Sin respuesta",
  no_aplica: "No aplica",
  duplicada: "Duplicada",
};

interface ChatProps {
  id: number;
  revision: number;
  actualizar: () => void;
  alResultado: (resultado: ResultadoAccion) => void;
}

export function ChatConversacion({ id, revision, actualizar, alResultado }: ChatProps) {
  const [anterior, setAnterior] = useState<number | null>(null);
  const [fichaVisible, setFichaVisible] = useState(true);
  return (
    <VistaChat key={anterior ?? "actual"} id={id} anterior={anterior} revision={revision} actualizar={actualizar}
      alResultado={alResultado} fichaVisible={fichaVisible} mostrarFicha={() => setFichaVisible(true)}
      alternarFicha={() => setFichaVisible((visible) => !visible)} abrirHistorial={setAnterior} />
  );
}

interface VistaProps extends ChatProps {
  anterior: number | null;
  fichaVisible: boolean;
  mostrarFicha: () => void;
  alternarFicha: () => void;
  abrirHistorial: (id: number | null) => void;
}

function VistaChat({
  id, anterior, revision, actualizar, alResultado, fichaVisible, mostrarFicha, alternarFicha, abrirHistorial,
}: VistaProps) {
  const [detalle, setDetalle] = useState<Detalle | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [paginas, setPaginas] = useState<{ mensajes: Mensaje[]; hayAnteriores: boolean } | null>(null);
  const [paginando, setPaginando] = useState(false);
  const lista = useRef<HTMLOListElement>(null);
  const paginaReciente = useRef<Mensaje[]>([]);
  const consultaPagina = useRef<AbortController | null>(null);
  const seguirUltimo = useRef(true);
  const alturaAnterior = useRef<number | null>(null);
  const ahora = useReloj(1000);
  const ruta = `/bandeja/conversaciones/${id}`;
  const parametros = anterior === null ? "" : `anterior=${anterior}`;
  const mensajes = detalle ? [
    ...(paginas?.mensajes.filter((m) => !detalle.mensajes.some((nuevo) => nuevo.id === m.id)) ?? []),
    ...detalle.mensajes,
  ] : [];
  const ultimoId = mensajes.at(-1)?.id;
  const ventana = minutosRestantes(detalle?.ventana_vence_en ?? null, ahora);
  const plazo = minutosRestantes(detalle?.primera_respuesta_vence_en ?? null, ahora);

  useEffect(() => {
    const controlador = new AbortController();
    api.get<Detalle>(`${ruta}?${parametros}`, controlador.signal)
      .then((datos) => {
        if (controlador.signal.aborted) return;
        const paginaPrevia = paginaReciente.current;
        paginaReciente.current = datos.mensajes;
        setPaginas((cargadas) => {
          // Conservar los mensajes ya visibles que salen de la ventana de los últimos 50.
          if (!cargadas) return null;
          return { ...cargadas, mensajes: [...new Map(
            [...cargadas.mensajes, ...paginaPrevia].map((m) => [m.id, m]),
          ).values()] };
        });
        setDetalle(datos);
        setError(null);
      })
      .catch((falla: unknown) => {
        if (controlador.signal.aborted) return;
        if (falla instanceof ErrorApi && [401, 403, 404].includes(falla.estado)) {
          setDetalle(null);
          setPaginas(null);
          consultaPagina.current?.abort();
        }
        setError(falla instanceof ErrorApi ? falla.message : "No se pudo cargar la conversación.");
      });
    return () => controlador.abort();
  }, [ruta, parametros, revision]);

  useEffect(() => () => consultaPagina.current?.abort(), []);

  useEffect(() => {
    if (!lista.current) return;
    if (alturaAnterior.current !== null) {
      lista.current.scrollTop += lista.current.scrollHeight - alturaAnterior.current;
      alturaAnterior.current = null;
    } else if (seguirUltimo.current) {
      lista.current.scrollTop = lista.current.scrollHeight;
    }
  }, [ultimoId, paginas]);

  async function cargarAnteriores() {
    const primero = mensajes[0];
    if (!primero || paginando) return;
    setPaginando(true);
    const controlador = new AbortController();
    consultaPagina.current = controlador;
    const consulta = new URLSearchParams(parametros);
    consulta.set("antes", String(primero.id));
    try {
      const pagina = await api.get<Detalle>(`${ruta}?${consulta}`, controlador.signal);
      if (controlador.signal.aborted) return;
      alturaAnterior.current = lista.current?.scrollHeight ?? null;
      setPaginas((cargadas) => ({
        mensajes: [...pagina.mensajes, ...(cargadas?.mensajes ?? [])],
        hayAnteriores: pagina.hay_anteriores,
      }));
    } catch (falla) {
      if (controlador.signal.aborted) return;
      if (falla instanceof ErrorApi && [401, 403, 404].includes(falla.estado)) {
        setDetalle(null);
        setPaginas(null);
      }
      setError(falla instanceof ErrorApi ? falla.message : "No se pudo cargar el historial.");
    } finally {
      if (!controlador.signal.aborted) setPaginando(false);
    }
  }

  return (
    <div className={detalle && fichaVisible ? "bandeja__detalle bandeja__detalle--ficha" : "bandeja__detalle"}>
      <section className="chat tarjeta" aria-labelledby="titulo-chat">
        <header className="chat__encabezado">
          <div>
            <h2 className="texto-subtitulo" id="titulo-chat">{detalle?.contacto || detalle?.ficha.telefono || "Conversación"}</h2>
            {detalle && <p className="texto-pequeno texto-suave">{detalle.linea} · {detalle.operador ?? "Sin operador asignado"}</p>}
            {plazo !== null && <p className="bandeja__plazo texto-pequeno">
              {plazo > 0 ? `Primera respuesta en ${plazo} min` : "Primera respuesta vencida"}
            </p>}
          </div>
          {detalle && <button type="button" className="boton boton--fantasma" aria-expanded={fichaVisible}
            aria-controls="ficha-contacto" onClick={alternarFicha}>{fichaVisible ? "Ocultar ficha" : "Mostrar ficha"}</button>}
        </header>
        {detalle?.acciones && (
          <AccionesConversacion ruta={ruta} permisos={detalle.acciones}
            alResultado={alResultado} mostrarFicha={mostrarFicha} />
        )}
        {anterior !== null && <button type="button" className="boton boton--fantasma"
          onClick={() => abrirHistorial(null)}>Volver al chat actual</button>}
        {error && <p role="alert" className="aviso aviso--critico">{error}</p>}
        {!detalle && !error && <p role="status">Cargando conversación…</p>}
        {(paginas?.hayAnteriores ?? detalle?.hay_anteriores) && (
          <button type="button" className="boton boton--fantasma" disabled={paginando}
            onClick={() => void cargarAnteriores()}>{paginando ? "Cargando…" : "Ver mensajes anteriores"}</button>
        )}
        {detalle && mensajes.length === 0 && <p className="texto-suave">Aún no hay mensajes.</p>}
        {detalle && mensajes.length > 0 && (
          <ol className="chat__mensajes" aria-label="Mensajes" tabIndex={0} ref={lista}
            onScroll={(evento) => {
              const { scrollHeight, scrollTop, clientHeight } = evento.currentTarget;
              seguirUltimo.current = scrollHeight - scrollTop - clientHeight < 32;
            }}>
            {mensajes.map((mensaje) => (
              <li className={`chat__mensaje chat__mensaje--${mensaje.direccion} chat__mensaje--${mensaje.autor_tipo}`} key={mensaje.id}>
                <div className="chat__meta texto-pequeno texto-suave">
                  <strong>{mensaje.direccion === "interna"
                    ? ["Nota interna", mensaje.autor].filter(Boolean).join(" · ")
                    : mensaje.autor ?? AUTORES[mensaje.autor_tipo]}</strong>
                  <time dateTime={mensaje.creado_en}>{formatoFecha.format(new Date(mensaje.creado_en))}</time>
                </div>
                {mensaje.tipo === "imagen" && <p><strong>Imagen</strong></p>}
                {mensaje.texto ? <p>{mensaje.texto}</p> : mensaje.tipo !== "imagen" && <p>Mensaje adjunto</p>}
                {mensaje.direccion === "saliente" && <p className="texto-pequeno texto-suave">{ENTREGA[mensaje.estado_entrega]}</p>}
                {mensaje.error_detalle && <p className="texto-pequeno">{mensaje.error_detalle}</p>}
              </li>
            ))}
          </ol>
        )}
        {detalle?.lectura_motivo && <p className="texto-pequeno texto-suave">{detalle.lectura_motivo}</p>}
        {detalle && !detalle.lectura && (
          <>
            {ventana === null || ventana <= 0
              ? <p className="aviso">El envío está fuera de la ventana de WhatsApp. Espera un mensaje del contacto para responder.</p>
              : ventana <= 120 && <p className="aviso">La ventana de WhatsApp vence en {ventana} min.</p>}
            <Compositor id={id} habilitado={ventana !== null && ventana > 0} alEnviar={actualizar} />
          </>
        )}
      </section>
      {detalle && fichaVisible && <Ficha detalle={detalle} abrirHistorial={abrirHistorial} />}
    </div>
  );
}

function Ficha({ detalle, abrirHistorial }: { detalle: Detalle; abrirHistorial: (id: number) => void }) {
  const ficha = detalle.ficha;
  return (
    <aside id="ficha-contacto" className="ficha tarjeta" aria-labelledby="titulo-ficha">
      <h2 id="titulo-ficha" className="texto-subtitulo">Ficha del contacto</h2>
      <dl>
        <dt>Nombre</dt><dd>{detalle.contacto || "Sin registrar"}</dd>
        <dt>Teléfono</dt><dd>{ficha.telefono ?? "Sin registrar"}</dd>
        <dt>Correo</dt><dd>{ficha.email ?? "Sin registrar"}</dd>
        {ficha.tutor && <><dt>Tutor</dt><dd>{ficha.tutor}</dd></>}
      </dl>
      <h3>Lead del periodo</h3>
      {ficha.periodo ? <>
        <p className="texto-pequeno texto-suave">{detalle.contacto && ficha.carrera && ficha.sede_lead ? "Ficha mínima completa" : "Ficha mínima incompleta"}</p>
        <dl>
          <dt>Periodo</dt><dd>{ficha.periodo}</dd>
          <dt>Etapa</dt><dd>{ficha.etapa ? ETAPAS[ficha.etapa] : "Sin etapa"}</dd>
          <dt>Carrera</dt><dd>{ficha.carrera ?? "Sin registrar"}</dd>
          <dt>Sede</dt><dd>{ficha.sede_lead ?? "Sin registrar"}</dd>
        </dl>
      </> : <p className="texto-suave">Sin lead en el periodo vigente.</p>}
      <h3>Conversaciones anteriores</h3>
      {ficha.anteriores.length === 0 ? <p className="texto-suave">No hay conversaciones cerradas.</p> : (
        <ul className="ficha__historial">
          {ficha.anteriores.map((anterior) => (
            <li key={anterior.id}>
              <button type="button" onClick={() => abrirHistorial(anterior.id)}>
                <strong>{anterior.linea}</strong>
                <span>{formatoFecha.format(new Date(anterior.abierta_en))} · {anterior.operador ?? "Sin operador"}</span>
                <span>{anterior.motivo_cierre ? MOTIVOS[anterior.motivo_cierre] : "Sin motivo registrado"}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
