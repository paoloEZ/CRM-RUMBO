# Anexo · Diccionario de datos (esquema v1)

Generado automáticamente desde `esquema_v1.sql` cargado en PostgreSQL 16 el 3 de diciembre de 2026. **No se edita a mano:** si cambia el esquema, se vuelve a generar.

Columnas: **Nulo** = admite vacío; **Clave** = PK (primaria), FK → tabla.columna (foránea), UQ (única). Los estados y tipos permitidos (restricciones CHECK) están en el SQL.

El tipo `real[]` de `articulo_fragmento.embedding` es `vector(768)` en producción (pgvector); la prueba local se hizo sin la extensión.


## Catálogos


### `departamento`

Los 9 departamentos de Bolivia. Residencia del contacto y ubicación de las sedes.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | smallint | no | PK |  |  |
| `codigo` | text | no | UQ |  |  |
| `nombre` | text | no | UQ |  |  |

### `sede`

Sedes o campus de la universidad.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | smallint | no | PK | identidad |  |
| `nombre` | text | no | UQ |  |  |
| `departamento_id` | smallint | no | FK → departamento.id |  |  |
| `ciudad` | text | no |  |  |  |
| `direccion` | text | sí |  |  |  |
| `activa` | boolean | no |  | true |  |

### `carrera`

Programas académicos ofertados (independiente de la sede).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | integer | no | PK | identidad |  |
| `nombre` | text | no | UQ |  |  |
| `area` | text | sí |  |  |  |
| `nivel` | text | no |  | 'pregrado'::text |  |
| `activa` | boolean | no |  | true |  |

### `oferta`

Qué carrera se dicta en qué sede y modalidad. Base de las fichas de carrera del repositorio.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | integer | no | PK | identidad |  |
| `carrera_id` | integer | no | FK → carrera.id |  |  |
| `sede_id` | smallint | no | FK → sede.id |  |  |
| `modalidad` | text | no |  | 'presencial'::text |  |
| `activa` | boolean | no |  | true |  |

Claves compuestas: UQ (carrera_id, sede_id, modalidad).

### `periodo`

Periodo académico al que se postula (ej. 1/2027) con sus fechas de captación (RN-20).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | smallint | no | PK | identidad |  |
| `codigo` | text | no | UQ |  | Formato S/AAAA: semestre y año. |
| `captacion_desde` | date | no |  |  |  |
| `captacion_hasta` | date | no |  |  |  |
| `inicio_clases` | date | sí |  |  |  |

### `motivo_perdida`

Por qué un prospecto no se inscribe (HU-16).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | smallint | no | PK | identidad |  |
| `nombre` | text | no | UQ |  |  |
| `activo` | boolean | no |  | true |  |

### `etiqueta`

Etiquetas libres para segmentar contactos.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | integer | no | PK | identidad |  |
| `nombre` | text | no | UQ |  |  |
| `color` | text | no |  | '#888888'::text |  |

### `unidad_educativa`

Colegios de procedencia (H10 del documento 06). Se alimenta al importar, vía alias (RN-43).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | integer | no | PK | identidad |  |
| `nombre` | text | no |  |  |  |
| `localidad` | text | sí |  |  |  |
| `departamento_id` | smallint | sí | FK → departamento.id |  |  |
| `activa` | boolean | no |  | true |  |

Claves compuestas: UQ (nombre, localidad).

### `medio_conocimiento`

Cómo conoció la universidad, según la persona (atribución declarada).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | smallint | no | PK | identidad |  |
| `nombre` | text | no | UQ |  |  |
| `activo` | boolean | no |  | true |  |

## Usuarios y configuración


### `usuario`

Personas que usan el CRM.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | integer | no | PK | identidad |  |
| `nombre` | text | no |  |  |  |
| `email` | text | no | UQ |  |  |
| `hash_contrasena` | text | no |  |  |  |
| `rol` | text | no |  |  |  |
| `activo` | boolean | no |  | true |  |
| `recibe_asignaciones` | boolean | no |  | true |  |
| `tope_conversaciones` | smallint | sí |  |  | Tope propio; si es NULL se usa el parámetro asignacion.tope_por_operador (RN-01). |
| `estado_disponibilidad` | text | no |  | 'desconectado'::text |  |
| `estado_cambiado_en` | timestamp with time zone | no |  | now() |  |
| `ultima_senal_en` | timestamp with time zone | sí |  |  | Última señal de vida de la sesión (heartbeat). Elegible si es de hace menos de 2 min (RN-01). |
| `ultima_asignacion_en` | timestamp with time zone | sí |  |  | Base de la rotación: recibe primero quien lleva más tiempo sin asignación (RN-03). |
| `creado_en` | timestamp with time zone | no |  | now() |  |
| `actualizado_en` | timestamp with time zone | no |  | now() |  |

### `usuario_estado_historial`

Cambios de disponibilidad (HU-05). Permite medir tiempo disponible por operador.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `usuario_id` | integer | no | FK → usuario.id |  |  |
| `estado` | text | no |  |  |  |
| `desde` | timestamp with time zone | no |  | now() |  |

Índices adicionales: `ix_usuario_estado_hist`.

### `usuario_sede`

Equipo responsable de cada sede (RN-80): los operadores que reciben primero sus conversaciones y trabajan sus bases. Un operador puede cubrir varias sedes.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `usuario_id` | integer | no | PK, FK → usuario.id |  |  |
| `sede_id` | smallint | no | PK, FK → sede.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Claves compuestas: PK (usuario_id, sede_id).

Índices adicionales: `ix_usuario_sede_sede`.

### `jornada`

Lo que el operador agrega al cerrar su jornada y el CRM no puede contar solo: comentarios de las páginas (hasta HU-43), otros canales y observaciones (RN-84). Todo lo demás del informe diario se calcula.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `usuario_id` | integer | no | FK → usuario.id |  |  |
| `fecha` | date | no |  |  |  |
| `sede_id` | smallint | sí | FK → sede.id |  |  |
| `comentarios_recibidos` | integer | no |  | 0 |  |
| `otros_recibidos` | integer | no |  | 0 |  |
| `observaciones` | text | sí |  |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |
| `actualizado_en` | timestamp with time zone | no |  | now() |  |

Índices adicionales: `ux_jornada`.

### `parametro`

Parámetros configurables (sección 6 de la especificación).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `clave` | text | no | PK |  |  |
| `valor` | jsonb | no |  |  |  |
| `descripcion` | text | no |  |  |  |
| `actualizado_por` | integer | sí | FK → usuario.id |  |  |
| `actualizado_en` | timestamp with time zone | no |  | now() |  |

### `horario_atencion`

Franjas de atención humana. dia_semana ISO: 1 = lunes, 7 = domingo. Hora de America/La_Paz.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | smallint | no | PK | identidad |  |
| `dia_semana` | smallint | no |  |  |  |
| `hora_inicio` | time without time zone | no |  |  |  |
| `hora_fin` | time without time zone | no |  |  |  |

### `feriado`

Días sin atención humana aunque sean hábiles.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `fecha` | date | no | PK |  |  |
| `descripcion` | text | no |  |  |  |

### `alias_catalogo`

Formas alternativas de escribir un valor de catálogo, aprendidas al importar (RN-43).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `tipo` | text | no |  |  |  |
| `texto_normalizado` | text | no |  |  |  |
| `ref_id` | bigint | sí |  |  | ID en la tabla del catálogo (carrera, sede, linea, unidad_educativa, medio_conocimiento). NULL = el texto significa "sin valor" (ej. "Otros"). |
| `creado_por` | integer | sí | FK → usuario.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Claves compuestas: UQ (tipo, texto_normalizado).

## Canales y contactos


### `linea`

Número de WhatsApp, página o cuenta que recibe mensajes (HU-36).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | smallint | no | PK | identidad |  |
| `canal` | text | no |  |  |  |
| `nombre` | text | no |  |  |  |
| `numero_e164` | text | sí |  |  |  |
| `externo_id` | text | no |  |  | Identificador en Meta: phone_number_id para WhatsApp; page id o IG id para los demás. |
| `sede_id` | smallint | sí | FK → sede.id |  | Sede asociada a la línea; sirve para deducir la sede de interés cuando el prospecto no la dice. |
| `es_prueba` | boolean | no |  | false |  |
| `activa` | boolean | no |  | true |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Claves compuestas: UQ (canal, externo_id).

### `contacto`

Una persona real, una sola vez (RN-31).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `nombre` | text | sí |  |  |  |
| `telefono_e164` | text | sí | UQ |  | Teléfono normalizado E.164 (RN-30). Único. |
| `ci` | text | sí | UQ |  | Carnet de identidad normalizado (sin espacios, en mayúsculas). Llega del cruce con inscritos (RN-41). |
| `email` | text | sí |  |  |  |
| `tipo` | text | no |  | 'sin_clasificar'::text |  |
| `sexo` | text | sí |  |  |  |
| `edad_declarada` | smallint | sí |  |  | Edad que dijo la persona; con edad_declarada_en permite calcular la edad actual (RN-33). |
| `edad_declarada_en` | date | sí |  |  |  |
| `fecha_nacimiento` | date | sí |  |  |  |
| `nivel_academico` | text | sí |  |  |  |
| `departamento_id` | smallint | sí | FK → departamento.id |  | Departamento de residencia (no la sede de interés, que va en el lead). |
| `localidad` | text | sí |  |  |  |
| `unidad_educativa_id` | integer | sí | FK → unidad_educativa.id |  |  |
| `sin_whatsapp` | boolean | no |  | false | El número no tiene WhatsApp o es equivocado (dato de una base importada o de una gestión). Se excluye de campañas por WhatsApp (RN-40). |
| `consentimiento_marketing` | boolean | no |  | false |  |
| `consentimiento_en` | timestamp with time zone | sí |  |  |  |
| `consentimiento_origen` | text | sí |  |  |  |
| `baja_marketing_en` | timestamp with time zone | sí |  |  |  |
| `fusionado_en_id` | bigint | sí | FK → contacto.id |  | Si no es NULL, este contacto fue fusionado en otro y ya no se usa (HU-18). |
| `tutor_contacto_id` | bigint | sí | FK → contacto.id |  | Padre, madre o tutor de un menor de 18: otro contacto de tipo tutor (RN-35). |
| `tutor_parentesco` | text | sí |  |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |
| `actualizado_en` | timestamp with time zone | no |  | now() |  |

Índices adicionales: `ix_contacto_nombre_trgm`.

### `contacto_identidad`

Identificador de la persona en cada canal. Une varios canales a un contacto (RN-31).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `contacto_id` | bigint | no | FK → contacto.id |  |  |
| `canal` | text | no |  |  |  |
| `externo_id` | text | no |  |  | WhatsApp: el BSUID (user_id del webhook), estable aunque la persona oculte su teléfono. Messenger: PSID. Instagram: IGSID. |
| `nombre_perfil` | text | sí |  |  | Nombre de perfil que envía el canal; no es un dato confirmado. |
| `username` | text | sí |  |  | Nombre de usuario de WhatsApp, si la persona lo adoptó. |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Claves compuestas: UQ (canal, externo_id).

Índices adicionales: `ix_identidad_contacto`.

### `contacto_etiqueta`

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `contacto_id` | bigint | no | PK, FK → contacto.id |  |  |
| `etiqueta_id` | integer | no | PK, FK → etiqueta.id |  |  |

Claves compuestas: PK (contacto_id, etiqueta_id).

## Campañas


### `campania`

Acción de marketing con fechas y presupuesto (HU-38).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | integer | no | PK | identidad |  |
| `nombre` | text | no | UQ |  |  |
| `canal` | text | no |  |  |  |
| `fecha_inicio` | date | sí |  |  |  |
| `fecha_fin` | date | sí |  |  |  |
| `presupuesto_bs` | numeric(12,2) | sí |  |  |  |
| `descripcion` | text | sí |  |  |  |
| `activa` | boolean | no |  | true |  |
| `creado_por` | integer | sí | FK → usuario.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

### `campania_anuncio`

Anuncios de una campaña. Un mensaje que llega desde un anuncio se atribuye por su ID (RN-23).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | integer | no | PK | identidad |  |
| `campania_id` | integer | no | FK → campania.id |  |  |
| `plataforma` | text | no |  |  |  |
| `anuncio_externo_id` | text | no |  |  |  |
| `nombre` | text | sí |  |  |  |

Claves compuestas: UQ (plataforma, anuncio_externo_id).

### `campania_contacto`

Contactos alcanzados por una campaña nueva: elegidos como audiencia (por ejemplo, por etiqueta de origen), llegados por un anuncio o agregados a mano. Reemplaza las copias de la base en cada Excel.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `campania_id` | integer | no | PK, FK → campania.id |  |  |
| `contacto_id` | bigint | no | PK, FK → contacto.id |  |  |
| `origen` | text | no |  |  |  |
| `agregado_en` | timestamp with time zone | no |  | now() |  |

Claves compuestas: PK (campania_id, contacto_id).

Índices adicionales: `ix_campania_contacto_contacto`.

## Importaciones e inscritos


### `importacion`

Una carga de Excel (HU-29, HU-30). Las bases de contactos son materia prima, no historial (RN-47).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `tipo` | text | no |  |  |  |
| `nombre_archivo` | text | no |  |  |  |
| `campania_id` | integer | sí | FK → campania.id |  |  |
| `periodo_id` | smallint | sí | FK → periodo.id |  |  |
| `pais_por_defecto` | character(2) | no |  | 'BO'::bpchar | País para teléfonos sin código de país (RN-30). |
| `sede_id` | smallint | sí | FK → sede.id |  | Datos a nivel de archivo (RN-44): sede, colegio y responsable que valen para todas las filas. |
| `unidad_educativa_id` | integer | sí | FK → unidad_educativa.id |  |  |
| `responsable` | text | sí |  |  |  |
| `etiqueta_id` | integer | sí | FK → etiqueta.id |  | Etiqueta de origen que reciben los contactos de una base (ej. "Base: Beca anticipada nov 2026"). |
| `hoja` | text | sí |  |  |  |
| `fila_encabezado` | smallint | no |  | 1 |  |
| `columna_inicio` | smallint | no |  | 1 |  |
| `mapeo_columnas` | jsonb | no |  | '{}' | Relación columna del archivo → campo del sistema, incluidas uniones de columnas y columnas de historial que se dejan sin importar (RN-47); se reutiliza en la siguiente carga. |
| `estado` | text | no |  | 'borrador'::text |  |
| `filas_total` | integer | no |  | 0 |  |
| `filas_nuevas` | integer | no |  | 0 |  |
| `filas_actualizadas` | integer | no |  | 0 |  |
| `filas_error` | integer | no |  | 0 |  |
| `creado_por` | integer | no | FK → usuario.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |
| `aplicada_en` | timestamp with time zone | sí |  |  |  |

### `importacion_fila`

Cada fila del archivo con su contenido original, para auditar la importación (RN-40).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `importacion_id` | bigint | no | FK → importacion.id |  |  |
| `numero_fila` | integer | no |  |  |  |
| `datos_originales` | jsonb | no |  |  |  |
| `resultado` | text | sí |  |  |  |
| `estado_telefono` | text | sí |  |  |  |
| `mensaje_error` | text | sí |  |  |  |
| `contacto_id` | bigint | sí | FK → contacto.id |  |  |

Claves compuestas: UQ (importacion_id, numero_fila).

### `inscrito`

Inscritos importados del Excel de Plataforma. Uno por CI y periodo o, sin CI, por teléfono, nombre y periodo (RN-42).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `periodo_id` | smallint | no | FK → periodo.id |  |  |
| `ci` | text | sí |  |  | Opcional: el informe actual de Plataforma no lo trae (H7 del documento 06). |
| `nombre_completo` | text | no |  |  |  |
| `nombre_normalizado` | text | no |  |  | Nombre sin tildes, signos ni mayúsculas, para cruzar y deduplicar (RN-41, RN-42). |
| `telefono_e164` | text | sí |  |  |  |
| `fecha_nacimiento` | date | sí |  |  |  |
| `sexo` | text | sí |  |  |  |
| `carrera_texto` | text | sí |  |  | Texto original del Excel; carrera_id es la equivalencia en el catálogo. |
| `carrera_id` | integer | sí | FK → carrera.id |  |  |
| `sede_texto` | text | sí |  |  |  |
| `sede_id` | smallint | sí | FK → sede.id |  |  |
| `fecha_inscripcion` | date | sí |  |  |  |
| `fecha_inscripcion_original` | text | sí |  |  |  |
| `fecha_dudosa` | boolean | no |  | false | La fecha original estaba fuera del periodo o era ilegible: fecha_inscripcion queda NULL (RN-46). |
| `unidad_educativa_texto` | text | sí |  |  |  |
| `unidad_educativa_id` | integer | sí | FK → unidad_educativa.id |  |  |
| `localidad` | text | sí |  |  |  |
| `medio_conocimiento_texto` | text | sí |  |  |  |
| `medio_conocimiento_id` | smallint | sí | FK → medio_conocimiento.id |  |  |
| `tipo_beca` | text | sí |  |  |  |
| `importacion_id` | bigint | no | FK → importacion.id |  |  |
| `contacto_id` | bigint | sí | FK → contacto.id |  |  |
| `estado_cruce` | text | no |  | 'pendiente'::text |  |
| `metodo_cruce` | text | sí |  |  |  |
| `cruzado_en` | timestamp with time zone | sí |  |  |  |
| `cruzado_por` | integer | sí | FK → usuario.id |  |  |

Índices adicionales: `ix_inscrito_estado`, `ix_inscrito_nombre_trgm`, `ix_inscrito_telefono`, `ux_inscrito_ci`, `ux_inscrito_sin_ci`.

### `inscrito_candidato`

Coincidencias dudosas para revisión manual (RN-41 paso 4, HU-31).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `inscrito_id` | bigint | no | PK, FK → inscrito.id |  |  |
| `contacto_id` | bigint | no | PK, FK → contacto.id |  |  |
| `puntaje` | real | no |  |  |  |
| `motivo` | text | no |  |  |  |

Claves compuestas: PK (inscrito_id, contacto_id).

## Leads y gestiones


### `lead`

Interés de un contacto en estudiar en un periodo. Uno por contacto y periodo (RN-20).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `contacto_id` | bigint | no | FK → contacto.id |  |  |
| `periodo_id` | smallint | no | FK → periodo.id |  |  |
| `carrera_id` | integer | sí | FK → carrera.id |  | Carrera de interés principal; las demás van en lead_interes. |
| `sede_id` | smallint | sí | FK → sede.id |  |  |
| `etapa` | text | no |  | 'nuevo'::text |  |
| `etapa_cambiada_en` | timestamp with time zone | no |  | now() |  |
| `motivo_perdida_id` | smallint | sí | FK → motivo_perdida.id |  |  |
| `motivo_perdida_detalle` | text | sí |  |  |  |
| `campania_origen_id` | integer | sí | FK → campania.id |  | Primer contacto del periodo (RN-23). |
| `canal_origen` | text | sí |  |  |  |
| `linea_origen_id` | smallint | sí | FK → linea.id |  |  |
| `modalidad` | text | sí |  |  |  |
| `medio_conocimiento_id` | smallint | sí | FK → medio_conocimiento.id |  |  |
| `operador_ultimo_id` | integer | sí | FK → usuario.id |  |  |
| `intencion_inscripcion_en` | timestamp with time zone | sí |  |  | Primera vez que expresó intención de inscribirse: la detecta la IA (RN-72) o la marca el operador en la ficha (RN-83). |
| `inscrito_id` | bigint | sí | FK → inscrito.id, UQ |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Claves compuestas: UQ (contacto_id, periodo_id).

Índices adicionales: `ix_lead_carrera_sede`, `ix_lead_periodo_etapa`.

### `lead_interes`

Carreras de interés adicionales a la principal (RN-20).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `lead_id` | bigint | no | PK, FK → lead.id |  |  |
| `carrera_id` | integer | no | PK, FK → carrera.id |  |  |
| `sede_id` | smallint | sí | FK → sede.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Claves compuestas: PK (lead_id, carrera_id).

### `lead_etapa_historial`

Cada cambio de etapa (HU-16). Base del embudo y de los tiempos entre etapas.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `lead_id` | bigint | no | FK → lead.id |  |  |
| `etapa_anterior` | text | sí |  |  |  |
| `etapa_nueva` | text | no |  |  |  |
| `origen` | text | no |  |  |  |
| `usuario_id` | integer | sí | FK → usuario.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Índices adicionales: `ix_lead_hist_lead`.

### `gestion`

Acciones de seguimiento fuera del chat: llamadas, mensajes, envíos masivos, visitas (RN-45, HU-40). Empiezan el día que el CRM entra en uso; no se importan (RN-47).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `contacto_id` | bigint | no | FK → contacto.id |  |  |
| `lead_id` | bigint | sí | FK → lead.id |  |  |
| `campania_id` | integer | sí | FK → campania.id |  |  |
| `tipo` | text | no |  |  |  |
| `resultado` | text | no |  |  | "inscrito" es una señal del operador; la inscripción se confirma solo con el cruce (RN-41). |
| `ocurrida_en` | timestamp with time zone | no |  |  |  |
| `proximo_contacto_en` | timestamp with time zone | sí |  |  |  |
| `usuario_id` | integer | sí | FK → usuario.id |  |  |
| `proposito` | text | no |  | 'seguimiento'::text | Para qué se hizo (RN-83): seguimiento de un interesado, contacto a una base importada, campaña, recuperación de un perdido o en espera, u otro. La interfaz lo propone según el contexto. |
| `nota` | text | sí |  |  |  |
| `origen` | text | no |  | 'manual'::text |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Índices adicionales: `ix_gestion_contacto`, `ix_gestion_pendiente`, `ix_gestion_usuario_fecha`.

## Conversaciones y mensajes


### `media`

Archivos (imágenes, audios, documentos) guardados por el sistema, recibidos o enviados.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `mime_tipo` | text | no |  |  |  |
| `tamano_bytes` | bigint | sí |  |  |  |
| `sha256` | text | sí |  |  |  |
| `ruta_almacenamiento` | text | no |  |  | Ruta en el almacenamiento propio (disco o S3 compatible); no la URL temporal de Meta. |
| `externo_media_id` | text | sí |  |  |  |
| `nombre_archivo` | text | sí |  |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

### `conversacion`

Episodio de atención entre un contacto y una línea (RN-12 a RN-16).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `contacto_id` | bigint | no | FK → contacto.id |  |  |
| `linea_id` | smallint | no | FK → linea.id |  |  |
| `lead_id` | bigint | sí | FK → lead.id |  |  |
| `estado` | text | no |  | 'en_cola'::text |  |
| `prioridad` | smallint | no |  | 0 | 0 = normal, 1 = alta. La cola atiende primero la alta (RN-07). |
| `operador_id` | integer | sí | FK → usuario.id |  |  |
| `abierta_en` | timestamp with time zone | no |  | now() |  |
| `asignada_en` | timestamp with time zone | sí |  |  |  |
| `primera_respuesta_en` | timestamp with time zone | sí |  |  |  |
| `primera_respuesta_vence_en` | timestamp with time zone | sí |  |  | Momento en que vence la primera respuesta, calculado en horario de atención (RN-05). |
| `ultimo_entrante_en` | timestamp with time zone | sí |  |  | Último mensaje del prospecto: controla la ventana de 24 h (RN-16) y el cierre por inactividad (RN-15). |
| `ultimo_saliente_en` | timestamp with time zone | sí |  |  |  |
| `cerrada_en` | timestamp with time zone | sí |  |  |  |
| `motivo_cierre` | text | sí |  |  |  |
| `cerrada_por` | integer | sí | FK → usuario.id |  |  |
| `abierta_fuera_de_horario` | boolean | no |  | false |  |
| `referral_anuncio_id` | text | sí |  |  | ID del anuncio de Meta que originó la conversación, si llegó por un anuncio (RN-23). |
| `reasignaciones` | smallint | no |  | 0 |  |
| `resumen_ia` | text | sí |  |  |  |
| `estado_ficha` | jsonb | no |  | '{}' | Estado de la ficha conversacional: evasivas por campo y si ya se envió el registro rápido (RN-75). |

Índices adicionales: `ix_conversacion_cola`, `ix_conversacion_contacto`, `ix_conversacion_inactiva`, `ix_conversacion_operador`, `ix_conversacion_vence`, `ux_conversacion_abierta`.

### `conversacion_asignacion`

Historial de quién atendió cada conversación y por qué (HU-11). asignado_por es NULL cuando asignó el sistema.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `conversacion_id` | bigint | no | FK → conversacion.id |  |  |
| `usuario_id` | integer | no | FK → usuario.id |  |  |
| `motivo` | text | no |  |  |  |
| `asignado_por` | integer | sí | FK → usuario.id |  |  |
| `inicio` | timestamp with time zone | no |  | now() |  |
| `fin` | timestamp with time zone | sí |  |  |  |
| `motivo_fin` | text | sí |  |  |  |

Índices adicionales: `ix_asignacion_usuario`, `ux_asignacion_vigente`.

### `mensaje`

Mensajes entrantes, salientes y notas internas (dirección "interna", HU-09).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `conversacion_id` | bigint | no | FK → conversacion.id |  |  |
| `direccion` | text | no |  |  |  |
| `autor_tipo` | text | no |  |  | app: respuesta enviada desde la app WhatsApp Business o un dispositivo vinculado (coexistencia, RN-19); no se sabe qué persona la escribió. |
| `autor_usuario_id` | integer | sí | FK → usuario.id |  |  |
| `tipo` | text | no |  | 'texto'::text |  |
| `texto` | text | sí |  |  |  |
| `media_id` | bigint | sí | FK → media.id |  |  |
| `articulo_version_id` | bigint | sí | FK → articulo_version.id |  | Versión del artículo del repositorio usada en el mensaje (RN-21, RN-62). |
| `externo_id` | text | sí |  |  | ID del mensaje en Meta (wamid). Único: evita duplicados por reintentos (RN-17). |
| `estado_entrega` | text | no |  | 'pendiente'::text |  |
| `error_detalle` | text | sí |  |  |  |
| `lote_id` | uuid | sí |  |  | Agrupa los mensajes de una ráfaga (RN-10). |
| `creado_en` | timestamp with time zone | no |  | now() |  |
| `entregado_en` | timestamp with time zone | sí |  |  |  |
| `leido_en` | timestamp with time zone | sí |  |  |  |
| `payload` | jsonb | sí |  |  | Contenido original recibido de Meta, para depuración. |

Índices adicionales: `ix_mensaje_conversacion`, `ux_mensaje_externo`.

## Derivaciones


### `derivacion`

Caso enviado a otra unidad (RN-50 a RN-53).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `conversacion_id` | bigint | no | FK → conversacion.id |  |  |
| `contacto_id` | bigint | no | FK → contacto.id |  |  |
| `lead_id` | bigint | sí | FK → lead.id |  |  |
| `unidad` | text | no |  | 'plataforma'::text |  |
| `tipo` | text | no |  |  |  |
| `datos` | jsonb | no |  |  | Datos mínimos según el tipo (RN-51), copiados al momento de derivar. |
| `estado` | text | no |  | 'pendiente_envio'::text |  |
| `creada_por` | integer | no | FK → usuario.id |  |  |
| `creada_en` | timestamp with time zone | no |  | now() |  |
| `enviada_en` | timestamp with time zone | sí |  |  |  |
| `vence_en` | timestamp with time zone | sí |  |  | enviada_en + plazo en horas hábiles (RN-52). |
| `confirmada_en` | timestamp with time zone | sí |  |  |  |
| `confirmada_por` | integer | sí | FK → usuario.id |  |  |
| `nota` | text | sí |  |  |  |

Índices adicionales: `ix_derivacion_pendiente`.

## Repositorio de conocimiento


### `articulo`

Ficha del repositorio de conocimiento (HU-20, HU-21).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `tipo` | text | no |  |  |  |
| `titulo` | text | no |  |  |  |
| `atajo` | text | sí |  |  | Atajo para insertar con "/" en el chat. Único entre publicados (RN-63). |
| `carrera_id` | integer | sí | FK → carrera.id |  |  |
| `sede_id` | smallint | sí | FK → sede.id |  |  |
| `estado` | text | no |  | 'borrador'::text |  |
| `vigente_desde` | timestamp with time zone | no |  | now() |  |
| `vigente_hasta` | timestamp with time zone | sí |  |  | Pasada esta fecha el artículo deja de mostrarse (RN-61). Obligatoria en promociones. |
| `responsable_id` | integer | no | FK → usuario.id |  |  |
| `version_actual_id` | bigint | sí | FK → articulo_version.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |
| `actualizado_en` | timestamp with time zone | no |  | now() |  |

Índices adicionales: `ix_articulo_titulo_trgm`, `ix_articulo_vigente`, `ux_articulo_atajo_publicado`.

### `articulo_version`

Versiones del contenido de un artículo (RN-62). Contenido en Markdown.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `articulo_id` | bigint | no | FK → articulo.id |  |  |
| `numero` | integer | no |  |  |  |
| `contenido` | text | no |  |  |  |
| `creado_por` | integer | no | FK → usuario.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Claves compuestas: UQ (articulo_id, numero).

### `articulo_media`

Imágenes o documentos que acompañan una versión del artículo.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `articulo_version_id` | bigint | no | PK, FK → articulo_version.id |  |  |
| `media_id` | bigint | no | PK, FK → media.id |  |  |
| `orden` | smallint | no |  | 1 |  |

Claves compuestas: PK (articulo_version_id, media_id).

### `articulo_fragmento`

Fragmentos del artículo con su embedding para la búsqueda semántica (RAG) de la IA.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `articulo_version_id` | bigint | no | FK → articulo_version.id |  |  |
| `orden` | smallint | no |  |  |  |
| `texto` | text | no |  |  |  |
| `embedding` | real[] | sí |  |  | Vector de 768 dimensiones (Gemini embeddings con output_dimensionality=768). Cambiar el modelo implica recalcular. |
| `modelo_embedding` | text | sí |  |  |  |

Claves compuestas: UQ (articulo_version_id, orden).

## IA


### `ia_ejecucion`

Cada uso de la IA y lo que hizo el humano con el resultado (RN-76).

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `tipo` | text | no |  |  |  |
| `conversacion_id` | bigint | no | FK → conversacion.id |  |  |
| `mensaje_disparador_id` | bigint | sí | FK → mensaje.id |  |  |
| `mensaje_generado_id` | bigint | sí | FK → mensaje.id |  |  |
| `proveedor` | text | no |  |  |  |
| `modelo` | text | no |  |  |  |
| `articulo_version_ids` | bigint[] | no |  | '{}' |  |
| `resultado` | jsonb | no |  |  | Salida estructurada: texto sugerido, campos extraídos con su confianza, resumen o clasificación. |
| `tokens_entrada` | integer | sí |  |  |  |
| `tokens_salida` | integer | sí |  |  |  |
| `latencia_ms` | integer | sí |  |  |  |
| `decision` | text | no |  | 'pendiente'::text |  |
| `decidido_por` | integer | sí | FK → usuario.id |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Índices adicionales: `ix_ia_conversacion`.

## Auditoría


### `auditoria`

Bitácora inmutable de acciones sensibles (HU-39, RN-91). usuario_id NULL = acción del sistema.

| Columna | Tipo | Nulo | Clave | Por defecto | Descripción |
|---|---|---|---|---|---|
| `id` | bigint | no | PK | identidad |  |
| `usuario_id` | integer | sí | FK → usuario.id |  |  |
| `accion` | text | no |  |  | Ej.: conversacion.tomar, conversacion.transferir, lead.cambiar_etapa, contacto.fusionar, exportacion.crear. |
| `entidad` | text | no |  |  |  |
| `entidad_id` | text | sí |  |  |  |
| `detalle` | jsonb | no |  | '{}' |  |
| `ip` | inet | sí |  |  |  |
| `creado_en` | timestamp with time zone | no |  | now() |  |

Índices adicionales: `ix_auditoria_entidad`, `ix_auditoria_fecha`.
