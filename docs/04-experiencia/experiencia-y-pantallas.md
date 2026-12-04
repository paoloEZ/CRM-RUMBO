# 04 · Experiencia, pantallas e identidad visual

**CRM de Marketing y Telemarketing** · Versión 0.3 (borrador) · 4 de diciembre de 2026

Este documento define **qué pantallas tiene el sistema, quién usa cada una y cómo se organizan**. Los wireframes y la identidad visual (nombre, colores, tipografía y componentes) están en dos diseños editables, enlazados en la sección 6. Las historias citadas (`HU-xx`) están en la [especificación funcional](../01-especificacion-funcional/especificacion-funcional.md).

---

## 1. Principios de experiencia

1. **El operador trabaja en una sola pantalla.** Lista de conversaciones, chat y ficha del prospecto conviven en la bandeja: atender, completar la ficha, insertar un artículo y derivar no requieren cambiar de pantalla (RNF-09).
2. **Lo urgente se ve primero.** La bandeja ordena por tiempo de espera del prospecto; los vencimientos (primera respuesta, ventana de 24 h, derivaciones) se marcan con color **y** texto, nunca solo con color.
3. **El sistema hace cumplir las reglas, la pantalla las explica.** Si algo no se puede hacer (tomar un chat ajeno dentro de tiempo, cerrar sin carrera ni sede, escribir fuera de la ventana de 24 h), el botón aparece deshabilitado con el motivo, en lugar de fallar después.
4. **Lo sugerido se distingue de lo confirmado.** Los datos que propone la IA se ven con un estilo propio y un botón de confirmar; nunca se confunden con datos verificados.
5. **Teclado primero para el operador.** Atajos para lo frecuente: `/` inserta un artículo, `Ctrl+Enter` envía, `Alt+↑/↓` cambia de conversación, `Ctrl+K` busca un contacto.
6. **Pensado para laptops de 1366×768.** Es el tamaño mínimo de diseño; en pantallas mayores, la ficha se muestra siempre abierta.
7. **Tema claro y oscuro.** Los operadores pasan muchas horas frente a la pantalla, sobre todo en el turno de la noche.
8. **Todo en español**, con fechas y horas de Bolivia.

---

## 2. Mapa de pantallas

| ID | Pantalla | Ruta | Roles | Historias | Prioridad |
|---|---|---|---|---|---|
| P01 | Iniciar sesión | `/login` | Todos | HU-34 | Demo |
| P02 | **Bandeja** (lista, chat, ficha) | `/bandeja` | Operador, administradora | HU-01 a HU-10, HU-15, HU-16, HU-20, HU-23 a HU-25, HU-27 | Demo |
| P03 | Cola (pestaña de la bandeja): primero la de mis sedes; las demás, si el desborde está activo | `/bandeja?vista=cola` | Operador, administradora | HU-06, RN-80, RN-81 | Demo |
| P04 | Contactos (buscador y "Mis sedes") | `/contactos` | Operador, administradora | HU-17 (Demo), HU-42 (MVP) | Demo |
| P05 | Detalle de contacto | `/contactos/:id` | Operador, administradora | HU-03, HU-16, HU-18, HU-19 | Demo |
| P06 | **Tablero en vivo**, agrupado por equipo de sede, con el interruptor de desborde | `/supervision` | Administradora | HU-12 a HU-14, HU-41 | Demo |
| P07 | Repositorio: lista y editor de artículos | `/repositorio`, `/repositorio/:id` | Todos (operador: solo borradores) | HU-20 a HU-22 | Demo |
| P08 | Derivaciones | `/derivaciones` | Operador, administradora | HU-27, HU-28 | MVP (en la demo, se derivan desde el chat) |
| P09 | **Importaciones**: asistente de carga y resultados | `/importaciones` | Administradora | HU-29 a HU-31 | Demo |
| P10 | Reportes: informe diario en el formato de la unidad, consolidado e indicadores, más los tableros de operación, embudo y perfil | `/reportes` | Administradora | HU-32, HU-33, HU-44 | Demo (tableros de Metabase) |
| P11 | Campañas | `/campanias` | Administradora | HU-38 | MVP |
| P12 | Administración: usuarios, equipos por sede, líneas, catálogos, parámetros, horario | `/admin/...` | Administradora, admin. técnico | HU-34 a HU-37, HU-41 | Demo (mínimo) |
| P13 | Bitácora | `/admin/bitacora` | Administradora, admin. técnico | HU-39 | MVP |
| P14 | Cierre de jornada: mi informe del día ya calculado y tres campos para completar (comentarios, otros recibidos, observaciones) | `/jornada` | Operador | HU-45 | MVP |

**Barra superior, en todas las pantallas:** selector de estado del usuario (disponible, en pausa, desconectado; HU-05), contador de conversaciones propias sobre el tope (por ejemplo, `5 / 8`), aviso de la cola y menú de usuario.

### 2.1 Navegación por rol

```mermaid
flowchart LR
    L[P01 Iniciar sesión] --> R{Rol}
    R -- Operador --> B[P02 Bandeja]
    R -- Administradora --> S[P06 Tablero en vivo]
    R -- Admin. técnico --> A[P12 Administración]
    B --> C[P04 Contactos] --> D[P05 Detalle de contacto]
    B --> K[P07 Repositorio]
    B --> V[P08 Derivaciones]
    S --> B
    S --> I[P09 Importaciones]
    S --> RP[P10 Reportes]
    S --> CA[P11 Campañas]
    S --> K
    S --> A
    A --> BI[P13 Bitácora]
```

La pantalla de inicio depende del rol: el operador entra a su bandeja; la administradora, al tablero en vivo.

---

## 3. La bandeja (P02)

Es la pantalla donde los operadores pasan casi toda la jornada, así que su diseño es prioritario.

**Disposición en tres columnas:**

| Columna | Ancho en 1366 px | Contenido |
|---|---|---|
| Lista | unos 320 px | Pestañas **Me deben respuesta** (cuenta para el tope), **Esperando al prospecto** y **Cola**. Cada fila: nombre o teléfono, línea y sede, último mensaje, tiempo de espera, etapa del lead, marcas de vencimiento. |
| Chat | flexible | Encabezado con el contacto, la línea, el operador asignado y las acciones **Tomar**, **Transferir**, **Derivar** y **Cerrar**. Mensajes con autor y estado de entrega; los de la IA y las notas internas con estilo propio. Abajo: el compositor con `/` para artículos, adjuntos, nota interna y la sugerencia de la IA cuando la hay. |
| Ficha | unos 340 px (se puede plegar) | Ficha mínima con indicador de completitud; datos sugeridos por la IA para confirmar; tutor si es menor; lead del periodo con su etapa; resumen de la IA; conversaciones anteriores. |

**Estados especiales que el diseño debe resolver:**

- Conversación ajena dentro de tiempo: solo lectura, con el botón **Tomar** deshabilitado y el motivo visible.
- Ventana de 24 h vencida: el compositor se reemplaza por un aviso (RN-16).
- Primera respuesta por vencer: cuenta regresiva en la fila y en el encabezado del chat.
- Ráfaga con muchos adjuntos: los adjuntos se agrupan en una cuadrícula plegable.
- Cierre: diálogo con los motivos de cierre; si falta carrera o sede, el diálogo lo indica y lleva a la ficha.

---

## 4. Colores con significado

Los estados se comunican con color **y** texto. Las tonalidades exactas están en el sistema de diseño (sección 6).

| Elemento | Valores | Tratamiento |
|---|---|---|
| Tiempo de espera | normal · por vencer · vencido | neutro · advertencia · crítico |
| Estado del operador | disponible · en pausa · desconectado | positivo · advertencia · neutro |
| Etapa del lead | nuevo, calificado, informado, en seguimiento, derivado · inscrito · perdido, en espera | escala de la marca · positivo · neutro apagado |
| Autor del mensaje | prospecto · operador · IA · nota interna | burbuja neutra · burbuja de la marca · burbuja con borde y marca "IA" · fondo de advertencia suave |
| Dato de la ficha | confirmado · sugerido por la IA | texto normal · texto en cursiva con fondo suave y botón de confirmar |

---

## 5. Accesibilidad mínima

- Contraste de texto AA (4.5:1) en ambos temas.
- Ningún estado comunicado solo por color.
- Todas las acciones alcanzables con teclado y foco visible.
- Tamaño mínimo de texto de 13 px en la bandeja.
- Avisos sonoros desactivables (HU-04).

---

## 6. Diseños editables

| Diseño | Qué contiene | Enlace |
|---|---|---|
| Sistema de diseño **Rumbo** | Nombre de trabajo, 18 colores en tema claro y oscuro (contraste AA verificado), tipografía Figtree, espaciado, radios, reglas de uso y voz de la interfaz | https://claude.ai/artifact/RwYRGTaZZsxHzoVFdSn6nN |
| Wireframes | P02 Bandeja, P06 Tablero en vivo y P09 Importación de inscritos (paso de revisión del cruce), con los colores y la tipografía de Rumbo | https://claude.ai/artifact/6Fwnb4FUK9AGdsqiCFUizr |

**Nombre de trabajo: Rumbo** ("cada consulta, un camino hacia la inscripción"). Es provisional: hay que verificar que esté disponible antes de usarlo oficialmente. Se eligió una identidad propia y distinta de la del sistema actual (fondo oscuro y verde tipo WhatsApp): índigo como color de marca y verde azulado reservado para todo lo que hace la IA.

Copia local de los tokens del sistema de diseño, para usar en el frontend: [`rumbo-tokens.json`](rumbo-tokens.json). La fuente de verdad es el sistema de diseño publicado; si cambia allí, se vuelve a copiar.

**Pendiente de wireframe:** editor de artículos del repositorio (P07), contactos (P04, P05) y administración (P12). Los datos que aparecen en los wireframes son de ejemplo.

---

## Historial de cambios

| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 2026-12-02 | Primer borrador: principios, mapa de pantallas, bandeja y colores con significado. |
| 0.2 | 2026-12-03 | Equipos por sede (especificación v0.6): cola por sedes, tablero agrupado por equipo con interruptor de desborde, "Mis sedes" en contactos, equipos en administración. En el chat, las respuestas enviadas desde la app WhatsApp se marcan "respondido desde la app" (RN-19). Los wireframes se actualizan al construir esas pantallas. |
| 0.3 | 2026-12-04 | Informe diario (especificación v0.7): P10 suma el informe en el formato de la unidad; nueva P14, cierre de jornada. En la ficha, la gestión pide propósito y hay una marca "Quiere inscribirse". |
