# 02 · Modelo de datos lógico

**CRM de Marketing y Telemarketing** · Versión 0.7 (borrador) · 3 de diciembre de 2026

Este documento explica **qué datos guarda el sistema y por qué están organizados así**. Lo acompañan dos archivos:

| Archivo | Para qué sirve |
|---|---|
| [`esquema_v1.sql`](esquema_v1.sql) | El modelo como SQL ejecutable en PostgreSQL 16 + pgvector. Base de la primera migración. |
| [`anexo-diccionario-de-datos.md`](anexo-diccionario-de-datos.md) | Las 43 tablas y sus 369 columnas, con tipo, nulabilidad, claves y descripción. Generado desde la base, no se edita a mano. |

Las reglas citadas (`RN-xx`, `HU-xx`) están en la [especificación funcional](../01-especificacion-funcional/especificacion-funcional.md).

---

## 1. Decisiones de diseño

| # | Decisión | Por qué |
|---|---|---|
| D1 | **Persona, episodio e interés son tres tablas distintas:** `contacto`, `conversacion` y `lead`. | Es lo que elimina la redundancia de los Excel: una campaña nueva no crea personas, solo relaciones. Además, una persona escribe muchas veces (conversaciones), pero en un periodo tiene un solo interés de estudio (lead). |
| D2 | **Identidades por canal** en `contacto_identidad` (`wa_id`, PSID, IGSID). | Cuando se conecten Facebook e Instagram, la misma persona se une a su contacto sin duplicarse. |
| D3 | **Teléfono E.164 único y CI único** en `contacto`. | Son las dos llaves del cruce con inscritos (RN-41) y la garantía de "una persona, una vez" (RN-31). |
| D4 | **Historiales que solo crecen:** `conversacion_asignacion`, `lead_etapa_historial`, `usuario_estado_historial`, `auditoria`. | Los reportes de tiempos, la conversión por operador y la auditoría salen de aquí, sin reconstruir el pasado. La bitácora tiene un trigger que impide editarla o borrarla (RN-91). |
| D5 | **Estados y tipos como `text` + `CHECK`**, no como `ENUM` de PostgreSQL. | Agregar un estado es cambiar una restricción en una migración; con `ENUM` el cambio es más rígido y no se puede quitar un valor. |
| D6 | **La base garantiza las invariantes críticas** (sección 4) con restricciones e índices únicos parciales. | Si el código tiene un error, la base rechaza el dato inválido en lugar de guardarlo. Las pruebas de la sección 7 lo confirman. |
| D7 | **Inscritos en tabla propia** (`inscrito`), vinculada al contacto, en lugar de escribir directo sobre el contacto. | Se conserva lo que dijo Plataforma tal cual (texto original de carrera y sede), se puede reimportar sin duplicar (RN-42) y los casos dudosos se revisan antes de vincular. |
| D8 | **Artículos versionados** (`articulo` + `articulo_version`). | Un mensaje enviado apunta a la versión exacta que se usó (RN-62): si mañana cambia un precio, el historial muestra lo que realmente se envió. |
| D9 | **`jsonb` solo para datos de forma variable:** datos de la derivación según su tipo, fila original de un Excel, mapeo de columnas, mensaje original de Meta, resultado de la IA, parámetros. | El resto está en columnas con tipo, para poder filtrar, indexar y reportar. |
| D10 | **Reportes por vistas `rpt_*`** con un rol de solo lectura. | Metabase nunca toca las tablas; las vistas agregadas no exponen nombres ni teléfonos (RN-90). |
| D11 | **Fusión de contactos sin borrar** (`contacto.fusionado_en_id`). | Una fusión no destruye datos y se puede auditar (HU-18). Las vistas ignoran los contactos fusionados. |
| D12 | **Fechas en `timestamptz`**; horario y plazos se calculan en `America/La_Paz`. | Evita errores de zona horaria entre el servidor, la base y los navegadores. |
| D13 | **Embeddings de 768 dimensiones** en `articulo_fragmento`. | Gemini permite reducir la dimensión de sus embeddings; 768 equilibra calidad, espacio y velocidad del índice HNSW. Cambiar de modelo implica recalcular los vectores. |
| D14 | **Esquema `crm`** separado de `public`. | Deja espacio para que n8n o Metabase usen sus propios esquemas en la misma instancia sin mezclarse. |
| D15 | **Alias de catálogo** en una sola tabla (`alias_catalogo`) para carreras, sedes, líneas, colegios, medios y resultados. | Los Excel reales escriben lo mismo de muchas formas (documento 06, H4). Lo que la administradora confirma una vez queda aprendido para siempre (RN-43). |
| D16 | **Gestiones** como entidad propia (`gestion`), separadas de los mensajes del chat. | Los operadores registran llamadas y envíos (documento 06, H6). Desde el primer día de uso quedan como historial con resultado de una lista fija; las de los Excel no se importan (D19). |
| D17 | **El inscrito no necesita CI.** Unicidad por CI cuando existe; si no, por teléfono + nombre normalizado (índices únicos parciales). | El informe de Plataforma no trae CI (documento 06, H7). |
| D18 | **El BSUID es la identidad de WhatsApp** (`contacto_identidad.externo_id`) y el contacto puede no tener teléfono. | Con los nombres de usuario de WhatsApp, el teléfono puede no llegar (documento 06, H2). |
| D19 | **Empezar limpio** (RN-47): de los Excel solo se importa la persona y su interés, con una etiqueta de origen y la marca `sin_whatsapp`. Historiales, gestiones y campañas pasadas quedan en los archivos. | Los Excel son materia prima para las campañas que vienen, no un pasado a reconstruir. Así el CRM arranca con datos limpios y procesos propios. |
| D20 | **Equipos por sede como relación simple** `usuario_sede`, sin tabla de equipos. El desborde es un parámetro. | El equipo de una sede son sus operadores: no hace falta otra entidad. Un operador puede cubrir varias sedes, y cambiar las parejas es editar filas. La sede de la conversación se deduce de la línea (o del lead en las corporativas), así que no se guarda dos veces. |
| D21 | **Las respuestas desde la app se guardan como mensajes** con autor `app` y sin usuario. | En coexistencia, alguien puede responder desde WhatsApp Web sin pasar por el CRM. Guardarlas mantiene el historial completo, detiene el temporizador y evita que otro operador responda lo mismo. No se inventa un autor que el CRM no conoce. |
| D22 | **El informe diario se calcula, no se captura.** Vista `rpt_jornada` con las columnas del formato de la unidad; solo lo que el CRM no ve va en la tabla `jornada`. Gestiones con `proposito` y lead con `intencion_inscripcion_en`. | Las cifras quedan verificables (regla de la unidad) y nadie llena una planilla. Una fila por funcionario, sede y día porque cada pareja cubre dos sedes. Si la vista se vuelve lenta con el volumen, se materializa cada noche sin cambiar Metabase. |

---

## 2. Diagramas entidad-relación

Los diagramas muestran entidades y relaciones; los atributos completos están en el anexo. Se ven en GitHub, GitLab y VS Code (con una extensión de Mermaid).

### 2.1 Atención: contactos, conversaciones y leads

```mermaid
erDiagram
    CONTACTO ||--o{ CONTACTO_IDENTIDAD : "se identifica en cada canal"
    CONTACTO |o--o{ CONTACTO : "tutor de un menor"
    CONTACTO ||--o{ CONVERSACION : "escribe"
    LINEA ||--o{ CONVERSACION : "recibe"
    SEDE |o--o{ LINEA : "asociada a"
    CONVERSACION ||--o{ MENSAJE : "contiene"
    MENSAJE }o--o| MEDIA : "adjunta"
    CONVERSACION ||--o{ CONVERSACION_ASIGNACION : "historial de"
    USUARIO ||--o{ CONVERSACION_ASIGNACION : "atiende"
    USUARIO |o--o{ CONVERSACION : "asignada a"
    USUARIO }o--o{ SEDE : "equipo de (usuario_sede)"
    USUARIO ||--o{ JORNADA : "cierra"
    CONTACTO ||--o{ LEAD : "un lead por periodo"
    PERIODO ||--o{ LEAD : "del periodo"
    CARRERA |o--o{ LEAD : "interés principal"
    SEDE |o--o{ LEAD : "sede de interés"
    LEAD ||--o{ LEAD_INTERES : "intereses adicionales"
    LEAD ||--o{ LEAD_ETAPA_HISTORIAL : "cambios de etapa"
    CONVERSACION }o--o| LEAD : "trabaja"
    CONVERSACION ||--o{ DERIVACION : "origina"
    LEAD |o--o| INSCRITO : "se confirma con"
    CONTACTO ||--o{ GESTION : "seguimiento"
    LEAD |o--o{ GESTION : "sobre el lead"

    CONTACTO {
        bigint id PK
        text telefono_e164 UK
        text ci UK
        text tipo
        text sexo
        smallint edad_declarada
    }
    CONVERSACION {
        bigint id PK
        text estado
        int operador_id FK
        timestamptz primera_respuesta_vence_en
        timestamptz ultimo_entrante_en
    }
    LEAD {
        bigint id PK
        bigint contacto_id FK
        smallint periodo_id FK
        text etapa
        bigint inscrito_id FK
    }
```

### 2.2 Campañas, importaciones, repositorio e IA

```mermaid
erDiagram
    CAMPANIA ||--o{ CAMPANIA_ANUNCIO : "anuncios de Meta"
    CAMPANIA ||--o{ CAMPANIA_CONTACTO : "audiencia"
    CONTACTO ||--o{ CAMPANIA_CONTACTO : "alcanzado por"
    CAMPANIA |o--o{ LEAD : "origen del lead"
    IMPORTACION ||--o{ IMPORTACION_FILA : "filas del archivo"
    IMPORTACION ||--o{ INSCRITO : "importa"
    PERIODO ||--o{ INSCRITO : "inscritos del periodo"
    INSCRITO ||--o{ INSCRITO_CANDIDATO : "coincidencias dudosas"
    CONTACTO ||--o{ INSCRITO_CANDIDATO : "candidato"
    CONTACTO |o--o{ INSCRITO : "vinculado"
    ARTICULO ||--|{ ARTICULO_VERSION : "versiones"
    ARTICULO_VERSION ||--o{ ARTICULO_FRAGMENTO : "fragmentos con embedding"
    ARTICULO_VERSION ||--o{ ARTICULO_MEDIA : "imágenes"
    MEDIA ||--o{ ARTICULO_MEDIA : "archivo"
    ARTICULO_VERSION |o--o{ MENSAJE : "usada en"
    CONVERSACION ||--o{ IA_EJECUCION : "usos de la IA"
    IMPORTACION |o--o| ETIQUETA : "etiqueta de origen"
    UNIDAD_EDUCATIVA |o--o{ CONTACTO : "colegio de procedencia"
    UNIDAD_EDUCATIVA |o--o{ INSCRITO : "colegio de procedencia"
    MEDIO_CONOCIMIENTO |o--o{ LEAD : "cómo nos conoció"
```

Tablas de soporte que no aparecen en los diagramas: `departamento`, `oferta`, `motivo_perdida`, `contacto_etiqueta`, `usuario_estado_historial`, `parametro`, `horario_atencion`, `feriado`, `alias_catalogo` y `auditoria`.

---

## 3. Catálogo de tablas

| Dominio | Tabla | Qué guarda | Reglas |
|---|---|---|---|
| Catálogos | `departamento` | Los 9 departamentos de Bolivia, para la residencia del contacto (datos iniciales incluidos) | — |
| | `sede` | Sedes o campus | HU-37 |
| | `carrera` | Programas académicos | HU-37 |
| | `oferta` | Qué carrera se dicta en qué sede y modalidad | HU-37 |
| | `unidad_educativa` | Colegios de procedencia | Documento 06, H10 |
| | `medio_conocimiento` | Cómo conoció la universidad (datos iniciales incluidos) | Documento 06, H10 |
| | `alias_catalogo` | Formas alternativas de escribir cada valor de catálogo | RN-43 |
| | `periodo` | Periodos (`1/2027`) con fechas de captación | RN-20 |
| | `motivo_perdida` | Por qué no se inscriben (datos iniciales incluidos) | HU-16 |
| | `etiqueta` | Etiquetas libres de segmentación | — |
| Usuarios | `usuario` | Personas que usan el CRM, rol, disponibilidad y datos de la rotación | RN-01, RN-03 |
| | `usuario_estado_historial` | Cambios de disponibilidad | HU-05 |
| | `usuario_sede` | Equipo responsable de cada sede | RN-80, HU-41 |
| | `jornada` | Lo que el operador agrega al cerrar el día: comentarios de las páginas, otros recibidos, observaciones | RN-84, HU-45 |
| Configuración | `parametro` | Parámetros configurables (datos iniciales incluidos) | Sección 6 de la especificación |
| | `horario_atencion` | Franjas de atención humana (datos iniciales incluidos) | RN-05, RN-09 |
| | `feriado` | Días sin atención | RN-05 |
| Canales | `linea` | Números y cuentas que reciben mensajes | HU-36 |
| Contactos | `contacto` | La persona, una sola vez, con su ficha mínima y consentimiento | RN-30 a RN-34 |
| | `contacto_identidad` | Identificador de la persona en cada canal | RN-31 |
| | `contacto_etiqueta` | Etiquetas por contacto | — |
| Campañas | `campania` | Campañas con fechas y presupuesto | HU-38 |
| | `campania_anuncio` | Anuncios de Meta de cada campaña | RN-23 |
| | `campania_contacto` | Audiencia de cada campaña nueva | RN-47 |
| Importación | `importacion` | Cada carga de Excel | HU-29, HU-30 |
| | `importacion_fila` | Cada fila con su contenido original y resultado | RN-40 |
| | `inscrito` | Inscritos de Plataforma, uno por CI y periodo (o por teléfono y nombre si no hay CI), con colegio, medio, beca y fechas dudosas | RN-41, RN-42, RN-46 |
| | `inscrito_candidato` | Coincidencias para revisión manual | HU-31 |
| Leads | `lead` | Interés por periodo, etapa, modalidad y atribución | RN-20 a RN-23 |
| | `gestion` | Llamadas, mensajes, envíos y visitas con su resultado | RN-45, HU-40 |
| | `lead_interes` | Carreras de interés adicionales | RN-20 |
| | `lead_etapa_historial` | Cada cambio de etapa | HU-16 |
| Atención | `conversacion` | Episodios de atención, estado y tiempos | RN-05, RN-12 a RN-16 |
| | `conversacion_asignacion` | Quién atendió y por qué (incluye el motivo `desborde`) | HU-11, RN-81 |
| | `mensaje` | Mensajes y notas internas, incluidas las respuestas desde la app | RN-10, RN-17, RN-18, RN-19 |
| | `media` | Archivos recibidos y enviados | — |
| Derivaciones | `derivacion` | Casos enviados a Plataforma | RN-50 a RN-53 |
| Repositorio | `articulo` | Fichas, promociones, guiones | RN-60 a RN-63 |
| | `articulo_version` | Versiones del contenido | RN-62 |
| | `articulo_media` | Imágenes de cada versión | HU-21 |
| | `articulo_fragmento` | Fragmentos con embedding para la IA | RN-71 |
| IA | `ia_ejecucion` | Cada uso de la IA y la decisión humana | RN-76 |
| Auditoría | `auditoria` | Bitácora inmutable | HU-39, RN-91 |

---

## 4. Quién garantiza cada regla

Lo que la base de datos puede garantizar, lo garantiza ella. El resto queda en el backend y debe tener pruebas automatizadas.

| Regla | La base de datos garantiza | El backend debe garantizar |
|---|---|---|
| Una conversación abierta por contacto y línea (RN-12) | Índice único parcial `ux_conversacion_abierta` | Buscar o crear la conversación en la misma transacción que guarda el mensaje |
| Un operador vigente por conversación (HU-11) | Índice único parcial `ux_asignacion_vigente` | Cerrar la asignación anterior antes de abrir la nueva |
| Estados coherentes de la conversación | `CHECK`: cerrada ⇔ motivo y fecha; asignada, en atención o esperando ⇒ operador; en cola ⇒ sin operador | Que cada transición sea válida (tabla 7.1 de la especificación) |
| Sin mensajes duplicados de Meta (RN-17) | Índice único `ux_mensaje_externo` | Usar `INSERT … ON CONFLICT DO NOTHING` al recibir webhooks |
| Un lead por contacto y periodo (RN-20) | `UNIQUE (contacto_id, periodo_id)` | Elegir el periodo de captación vigente |
| Lead calificado o posterior con carrera y sede | `CHECK` en `lead` | Avanzar etapas automáticas (RN-21) |
| Perdido con motivo; inscrito con su registro | `CHECK` en `lead` | — |
| Inscrito único (RN-42) | Índices únicos parciales `ux_inscrito_ci` y `ux_inscrito_sin_ci` | Normalizar CI, teléfono y nombre antes de guardar |
| Gestión con resultado de la lista; "volver a contactar" con fecha (RN-45) | `CHECK` en `gestion` | Resolver los textos importados con alias (RN-43) |
| Alias único por tipo y texto (RN-43) | `UNIQUE (tipo, texto_normalizado)` | Normalizar el texto con la misma función que el importador |
| Teléfono y CI únicos (RN-31) | `UNIQUE` y formato E.164 por `CHECK` | Normalizar el teléfono (RN-30) antes de buscar o guardar |
| Promoción con fecha de fin (HU-21) | `CHECK` en `articulo` | Ocultar lo vencido (RN-61) |
| Atajo único entre publicados (RN-63) | Índice único parcial | — |
| Bitácora inmutable (RN-91) | Trigger que rechaza `UPDATE` y `DELETE` | Registrar cada acción sensible |
| Rotación equitativa (RN-03) | — | Consulta de la sección 5.1 con bloqueo de fila |
| Equipo primero y desborde (RN-80, RN-81) | Un operador una sola vez por sede (`PRIMARY KEY`) | Consulta de la sección 5.1: equipo primero, el resto solo con desborde |
| Informe diario verificable (RN-82) | Un cierre de jornada por funcionario, día y sede (`UNIQUE`); cantidades no negativas | Vista `rpt_jornada`: todo lo demás se calcula de los registros |
| Respuesta desde la app sin autor inventado (RN-19) | `CHECK`: autor `app` ⇒ saliente y sin usuario | Detener el temporizador y aplicar RN-13 al recibir la copia |
| Temporizadores (RN-05, RN-15, RN-52) | Índices para encontrar lo vencido rápido | Tarea programada cada minuto |
| No sobrescribir datos confirmados (RN-32) | — | Lógica de importación y de la IA |

---

## 5. Consultas clave

### 5.1 Elegir operador: equipo de la sede, rotación y desborde (RN-01 a RN-03, RN-80, RN-81)

Probada contra el esquema (pruebas 31 a 35). Parámetros: `:sede_id`, la sede de la conversación (`coalesce(linea.sede_id, lead.sede_id)`, puede ser nula) y `:desborde`, el valor de `asignacion.desborde_activo`. Primero se ordena al equipo, de modo que el resto solo recibe cuando nadie del equipo es elegible. `FOR UPDATE … SKIP LOCKED` evita que dos asignaciones simultáneas elijan al mismo operador cuando le queda un solo lugar.

```sql
WITH tope AS (
  SELECT (valor)::text::int AS t FROM crm.parametro WHERE clave = 'asignacion.tope_por_operador'
), carga AS (
  SELECT operador_id, count(*) AS n
  FROM crm.conversacion
  WHERE estado IN ('asignada', 'en_atencion')
  GROUP BY operador_id
), equipo AS (
  SELECT usuario_id FROM crm.usuario_sede WHERE sede_id = :sede_id
)
SELECT u.id,
       CASE WHEN :sede_id IS NOT NULL AND e.usuario_id IS NULL AND EXISTS (SELECT 1 FROM equipo)
            THEN 'desborde' ELSE 'rotacion' END AS motivo
FROM crm.usuario u
CROSS JOIN tope
LEFT JOIN carga c  ON c.operador_id = u.id
LEFT JOIN equipo e ON e.usuario_id = u.id
WHERE u.activo
  AND u.recibe_asignaciones
  AND u.estado_disponibilidad = 'disponible'
  AND u.ultima_senal_en > now() - interval '2 minutes'
  AND coalesce(c.n, 0) < coalesce(u.tope_conversaciones, tope.t)
  -- AND u.id <> :operador_excluido   (RN-05: excluir a quien dejó vencer la conversación)
  AND (:sede_id IS NULL                          -- sin sede: todos
       OR e.usuario_id IS NOT NULL               -- del equipo
       OR NOT EXISTS (SELECT 1 FROM equipo)      -- sede sin equipo: todos
       OR :desborde)                             -- desborde: el resto, después del equipo
ORDER BY (e.usuario_id IS NULL), u.ultima_asignacion_en ASC NULLS FIRST, coalesce(c.n, 0), u.id
LIMIT 1
FOR UPDATE OF u SKIP LOCKED;
```

En la misma transacción: actualizar la conversación (`estado = 'asignada'`, `operador_id`, `asignada_en`, `primera_respuesta_vence_en`), insertar en `conversacion_asignacion` con el motivo devuelto y actualizar `usuario.ultima_asignacion_en`. La continuidad (RN-04) se resuelve antes de esta consulta.

### 5.2 Siguiente conversación de la cola (RN-07)

Para el operador `:operador_id` que acaba de liberar espacio: primero lo de sus sedes, lo que no tiene sede y lo de sedes sin equipo; lo de otras sedes, solo con desborde.

```sql
SELECT cv.id
FROM crm.conversacion cv
JOIN crm.linea li     ON li.id = cv.linea_id
LEFT JOIN crm.lead ld ON ld.id = cv.lead_id
CROSS JOIN LATERAL (SELECT coalesce(li.sede_id, ld.sede_id) AS sede_id) s
CROSS JOIN LATERAL (
  SELECT s.sede_id IS NULL
      OR EXISTS (SELECT 1 FROM crm.usuario_sede us WHERE us.sede_id = s.sede_id AND us.usuario_id = :operador_id)
      OR NOT EXISTS (SELECT 1 FROM crm.usuario_sede us WHERE us.sede_id = s.sede_id) AS propia
) p
WHERE cv.estado = 'en_cola'
  AND (p.propia OR :desborde)
ORDER BY NOT p.propia, cv.prioridad DESC, cv.abierta_en   -- prioridad: 1 = alta, 0 = normal
LIMIT 1
FOR UPDATE OF cv SKIP LOCKED;
```

`prioridad` es numérica a propósito: con texto (`'alta'`, `'normal'`), el orden alfabético pondría las normales primero.

### 5.3 Temporizadores (tarea programada cada minuto)

```sql
-- RN-05: primera respuesta vencida → vuelve a la cola
SELECT id, operador_id FROM crm.conversacion
WHERE estado = 'asignada' AND primera_respuesta_en IS NULL AND primera_respuesta_vence_en <= now();

-- RN-15: 72 h sin respuesta del prospecto → cerrar como sin_respuesta
SELECT id FROM crm.conversacion
WHERE estado = 'esperando_prospecto'
  AND ultimo_entrante_en <= now() - interval '72 hours';

-- RN-52: derivaciones vencidas
SELECT id FROM crm.derivacion WHERE estado = 'enviada' AND vence_en < now();
```

El plazo de primera respuesta se calcula con las franjas y los feriados vigentes al asignar. La migración `0002` del backend añade `conversacion.operador_excluido_id` para excluir al anterior hasta la siguiente asignación registrada. El plazo de 72 horas para el cierre es el valor inicial de `cierre.inactividad_horas`.

Cada una usa un índice parcial pensado para ella (`ix_conversacion_vence`, `ix_conversacion_inactiva`, `ix_derivacion_pendiente`).

---

## 6. Seguridad de los datos

**Datos personales** (no aparecen en las vistas de reporte agregadas): `contacto.nombre`, `telefono_e164`, `ci`, `email`, `fecha_nacimiento`, `localidad`; `inscrito.ci`, `nombre_completo`, `telefono_e164`, `fecha_nacimiento`; el texto de los mensajes; `derivacion.datos`; `importacion_fila.datos_originales`.

**Roles de base de datos previstos:**

| Rol | Permisos | Lo usa |
|---|---|---|
| `crm_app` | Lectura y escritura en el esquema `crm`, sin `DELETE` en `auditoria` | Backend |
| `crm_automatizacion` | Lectura de lo necesario; escritura solo vía la API del backend (preferido) | n8n |
| `metabase_lector` | Solo `SELECT` sobre las vistas `rpt_*` | Metabase |
| `crm_migraciones` | Dueño del esquema; solo para aplicar migraciones | Despliegue |

---

## 7. Validación realizada

El esquema se cargó en PostgreSQL 16 el 2 de diciembre de 2026 (sin pgvector: la columna de embeddings se probó como `real[]` y el índice HNSW se omitió). Resultado: **43 tablas, 4 vistas, datos iniciales cargados, sin errores** (última carga: 4 de diciembre, versión 1.6). Luego se probaron las reglas con datos de ejemplo. Los archivos y el script para repetirlas están en [`pruebas/`](pruebas/README.md):

| # | Prueba | Esperado | Resultado |
|---|---|---|---|
| 1 | Segunda conversación abierta para el mismo contacto y línea | Rechazo | ✅ Rechazada |
| 2 | Conversación `asignada` sin operador | Rechazo | ✅ Rechazada |
| 3 | Rotación con 4 usuarios (uno en pausa, una administradora sin asignaciones) | Elige a quien nunca recibió | ✅ Correcto |
| 4 | Asignación válida | Aceptada | ✅ |
| 5 | Segunda asignación vigente para la misma conversación | Rechazo | ✅ Rechazada |
| 6 | Mensaje repetido de Meta (mismo `wamid`) | Rechazo | ✅ Rechazado |
| 7 | Lead `calificado` sin carrera | Rechazo | ✅ Rechazado |
| 8 | Lead `nuevo` que pasa a `calificado` con carrera y sede | Aceptado | ✅ |
| 9 | Segundo lead del mismo contacto y periodo | Rechazo | ✅ Rechazado |
| 10 | Lead `perdido` sin motivo | Rechazo | ✅ Rechazado |
| 11 | Lead `inscrito` sin registro de inscrito | Rechazo | ✅ Rechazado |
| 12 | Cruce: inscrito vinculado y lead `inscrito` | Aceptado | ✅ |
| 13 | Inscrito repetido (mismo CI y periodo) | Rechazo | ✅ Rechazado |
| 14 | Cierre sin motivo | Rechazo | ✅ Rechazado |
| 15 | Cierre válido y nueva conversación del mismo contacto | Aceptado | ✅ |
| 16 | Promoción sin fecha de fin | Rechazo | ✅ Rechazada |
| 17 | Atajo repetido entre artículos publicados | Rechazo | ✅ Rechazado |
| 18 | Modificar la bitácora | Rechazo | ✅ Rechazada por el trigger |
| 19 | Vistas `rpt_lead` y `rpt_conversacion` | Datos correctos, rango de edad calculado | ✅ |
| 20 | Orden de la cola con una conversación de prioridad alta más reciente que una normal | La alta primero | ✅ Correcto |
| 21 | Inscrito sin CI repetido (mismo teléfono y nombre) | Rechazo | ✅ Rechazado |
| 22 | Inscrito sin CI con el mismo nombre y otro teléfono | Aceptado (puede ser otra persona) | ✅ |
| 23 | Inscrito con fecha dudosa: fecha vacía y texto original guardado | Aceptado | ✅ |
| 24 | Gestión "volver a contactar" sin fecha de próximo contacto; gestión con origen "importación" | Ambas rechazadas (RN-45, RN-47) | ✅ Rechazadas |
| 25 | Resultado de gestión fuera de la lista | Rechazo | ✅ Rechazado |
| 26 | Alias repetido | Rechazo | ✅ Rechazado |
| 27 | Base de contactos con etiqueta, país Brasil y colegio; otra sin etiqueta; otra con un país no permitido | La primera aceptada, las otras rechazadas | ✅ |
| 28 | Contacto sin teléfono identificado por su BSUID | Aceptado | ✅ |
| 29 | Vista `rpt_lead` con modalidad, medio de conocimiento y colegio | Columnas presentes | ✅ |
| 30 | El mismo operador dos veces en la misma sede | Rechazo | ✅ Rechazado |
| 31 | Rotación para una sede con su pareja disponible y otro operador libre hace más tiempo | Elige a la pareja (`rotacion`) | ✅ Correcto |
| 32 | Pareja en pausa, desborde activo | Elige a otro operador (`desborde`) | ✅ Correcto |
| 33 | Pareja en pausa, desborde inactivo | Nadie: queda en la cola | ✅ Correcto |
| 34 | Sede sin equipo, desborde inactivo | Elige entre todos (`rotacion`) | ✅ Correcto |
| 35 | Línea corporativa sin sede | Elige entre todos (`rotacion`) | ✅ Correcto |
| 36 | Respuesta desde la app: saliente sin usuario; entrante; con usuario | La primera aceptada, las otras rechazadas | ✅ |
| 37 | Asignación con motivo `desborde` | Aceptada | ✅ |
| 38 | Vista `rpt_conversacion`: sede de atención de una línea corporativa (por el lead), desborde y respuesta desde la app | Datos correctos | ✅ |
| 39 | Parámetro de desborde y horario de domingo cargados | Presentes | ✅ |
| 40 | Cola (consulta 5.2): el operador recibe primero lo de sus sedes, lo sin sede y lo de sedes sin equipo, por orden de llegada; lo de otras sedes, solo con desborde | Orden correcto con y sin desborde | ✅ |
| 41 | Informe diario (`rpt_jornada`) contra una jornada simulada: recibidos por canal y por quien tenía la conversación, respuestas, seguimientos, gestiones por propósito, pendientes, interesados, intención, derivados, inscritos, horas y observaciones; filas propias de la IA y de la app | Las 5 filas coinciden con lo esperado | ✅ |
| 42 | Cumplimiento de seguimiento (`rpt_seguimiento_programado`) | Uno cumplido, otro no | ✅ |

---

## 8. Pendientes

| # | Pendiente | Depende de |
|---|---|---|
| 1 | Nombrar explícitamente las restricciones `CHECK` (por ejemplo `ck_lead_perdido_motivo`), para que el backend traduzca cada error a un mensaje claro | Primera migración |
| 2 | Cargar los catálogos reales de sedes, carreras y oferta | Lista oficial de carreras por sede |
| 3 | ~~Ajustar las columnas de `inscrito` y el mapeo de importación~~ Hecho en la versión 0.4 con las muestras reales | — |
| 4 | Definir dónde se guardan los archivos (`media.ruta_almacenamiento`): disco del servidor o almacenamiento compatible con S3 | Decisión de infraestructura |
| 5 | Política de retención de mensajes (propuesta: 24 meses) y, con volumen alto, particionar `mensaje` por mes | Aprobación; volumen real del piloto |
| 6 | Confirmar los nombres de modelo vigentes al implementar (la dimensión 768 quedó confirmada en el documento 03) | Implementación |

---

## Historial de cambios

| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 2026-12-02 | Primer borrador: 37 tablas, 2 vistas de reporte, datos iniciales y pruebas de reglas. |
| 0.2 | 2026-12-02 | `conversacion.prioridad` pasa a número (corrige el orden de la cola); nueva columna `conversacion.estado_ficha` (RN-75) y parámetros de la IA en los datos iniciales. Pruebas repetidas sin cambios en los resultados. |
| 0.3 | 2026-12-02 | `contacto.tutor_contacto_id` y `tutor_parentesco`: el tutor de un menor es otro contacto vinculado (RN-35). |
| 0.4 | 2026-12-03 | Cambios por el análisis de los Excel reales (documento 06): tablas `gestion`, `alias_catalogo`, `unidad_educativa`, `medio_conocimiento`; `inscrito` sin CI obligatorio y con colegio, medio, beca y fechas dudosas; `importacion` con país por defecto y datos a nivel de archivo; `lead` con modalidad y medio; BSUID en `contacto_identidad`. Pruebas 21 a 29. |
| 0.5 | 2026-12-03 | Empezar limpio (RN-47, D19): `gestion` solo manual o del sistema; `importacion` de tipo `base_contactos` con etiqueta de origen; `contacto.sin_whatsapp`; `campania_contacto` como audiencia de campañas nuevas; alias sin resultados de gestión. Pruebas 24 y 27 actualizadas. |
| 0.6 | 2026-12-03 | Equipos por sede y desborde (D20): tabla `usuario_sede`, motivo de asignación `desborde`, parámetro `asignacion.desborde_activo`; consultas 5.1 y 5.2 reescritas. Respuestas desde la app en coexistencia (D21): autor de mensaje `app`. Vista `rpt_conversacion` con sede de atención, desborde y respuesta desde la app. Horario de 07:45 y domingo. Pruebas 30 a 39. |
| 0.7 | 2026-12-04 | Informe diario (D22): tabla `jornada`, `gestion.proposito`, `lead.intencion_inscripcion_en`, vistas `rpt_jornada` y `rpt_seguimiento_programado` con dos funciones de atribución. El desborde arranca apagado. Pruebas 41 y 42. |
