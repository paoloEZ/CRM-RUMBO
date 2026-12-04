-- CONGELADO: copia del esquema de diseño v1.6 (docs/02-modelo-de-datos/esquema_v1.sql, 4 de diciembre de 2026).
-- No se edita. Los cambios al esquema van en una migración nueva (ver backend/README.md).

-- =====================================================================
-- CRM de Marketing y Telemarketing · Esquema PostgreSQL v1 (borrador)
-- Fecha: 2026-12-04 (v1.6: informe diario de telemarketing, RN-82 a RN-84; desborde apagado al arrancar; antes v1.5: equipos por sede, RN-19, RN-80, RN-81) · PostgreSQL 16 + pgvector
--
-- Fuente: docs/02-modelo-de-datos/modelo-de-datos-logico.md
-- Las reglas citadas (RN-xx, HU-xx) están en
-- docs/01-especificacion-funcional/especificacion-funcional.md
--
-- Convenciones:
--   * Tablas y columnas en español, sin tildes, en singular.
--   * PK: bigint GENERATED ALWAYS AS IDENTITY (salvo catálogos pequeños).
--   * Fechas y horas: timestamptz (se muestran en America/La_Paz).
--   * Estados y tipos: text + CHECK (más fácil de migrar que ENUM).
--   * Este archivo es la base de la primera migración (Alembic).
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS vector;     -- pgvector: búsqueda semántica del repositorio
CREATE EXTENSION IF NOT EXISTS pg_trgm;    -- búsqueda aproximada de nombres (cruce y buscador)

CREATE SCHEMA IF NOT EXISTS crm;
SET search_path TO crm, public;

-- ---------------------------------------------------------------------
-- Utilidades
-- ---------------------------------------------------------------------

CREATE OR REPLACE FUNCTION crm.fn_actualizado_en() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  NEW.actualizado_en := now();
  RETURN NEW;
END $$;

-- Edad actual: fecha de nacimiento si existe; si no, edad declarada + años transcurridos (RN-33)
CREATE OR REPLACE FUNCTION crm.fn_edad_actual(p_fecha_nacimiento date, p_edad_declarada smallint, p_edad_declarada_en date)
RETURNS integer LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN p_fecha_nacimiento IS NOT NULL
      THEN date_part('year', age(current_date, p_fecha_nacimiento))::int
    WHEN p_edad_declarada IS NOT NULL AND p_edad_declarada_en IS NOT NULL
      THEN p_edad_declarada + date_part('year', age(current_date, p_edad_declarada_en))::int
    ELSE NULL
  END
$$;

CREATE OR REPLACE FUNCTION crm.fn_rango_edad(p_edad integer) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE
    WHEN p_edad IS NULL THEN 'sin dato'
    WHEN p_edad < 18 THEN 'menos de 18'
    WHEN p_edad <= 20 THEN '18 a 20'
    WHEN p_edad <= 24 THEN '21 a 24'
    WHEN p_edad <= 29 THEN '25 a 29'
    WHEN p_edad <= 39 THEN '30 a 39'
    ELSE '40 o más'
  END
$$;

-- =====================================================================
-- 1. Catálogos
-- =====================================================================

CREATE TABLE departamento (
  id          smallint PRIMARY KEY,
  codigo      text NOT NULL UNIQUE,
  nombre      text NOT NULL UNIQUE
);
COMMENT ON TABLE departamento IS 'Los 9 departamentos de Bolivia. Residencia del contacto y ubicación de las sedes.';

CREATE TABLE sede (
  id              smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre          text NOT NULL UNIQUE,
  departamento_id smallint NOT NULL REFERENCES departamento(id),
  ciudad          text NOT NULL,
  direccion       text,
  activa          boolean NOT NULL DEFAULT true
);
COMMENT ON TABLE sede IS 'Sedes o campus de la universidad.';

CREATE TABLE carrera (
  id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre  text NOT NULL UNIQUE,
  area    text,
  nivel   text NOT NULL DEFAULT 'pregrado'
          CHECK (nivel IN ('pregrado', 'posgrado', 'diplomado', 'curso', 'preuniversitario')),
  activa  boolean NOT NULL DEFAULT true
);
COMMENT ON TABLE carrera IS 'Programas académicos ofertados (independiente de la sede).';

CREATE TABLE oferta (
  id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  carrera_id integer NOT NULL REFERENCES carrera(id),
  sede_id    smallint NOT NULL REFERENCES sede(id),
  modalidad  text NOT NULL DEFAULT 'presencial'
             CHECK (modalidad IN ('presencial', 'semipresencial', 'virtual')),
  activa     boolean NOT NULL DEFAULT true,
  UNIQUE (carrera_id, sede_id, modalidad)
);
COMMENT ON TABLE oferta IS 'Qué carrera se dicta en qué sede y modalidad. Base de las fichas de carrera del repositorio.';

CREATE TABLE periodo (
  id                      smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  codigo                  text NOT NULL UNIQUE CHECK (codigo ~ '^[12]/[0-9]{4}$'),
  captacion_desde         date NOT NULL,
  captacion_hasta         date NOT NULL,
  inicio_clases           date,
  CHECK (captacion_hasta >= captacion_desde)
);
COMMENT ON TABLE periodo IS 'Periodo académico al que se postula (ej. 1/2027) con sus fechas de captación (RN-20).';
COMMENT ON COLUMN periodo.codigo IS 'Formato S/AAAA: semestre y año.';

CREATE TABLE motivo_perdida (
  id      smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre  text NOT NULL UNIQUE,
  activo  boolean NOT NULL DEFAULT true
);
COMMENT ON TABLE motivo_perdida IS 'Por qué un prospecto no se inscribe (HU-16).';

CREATE TABLE etiqueta (
  id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre  text NOT NULL UNIQUE,
  color   text NOT NULL DEFAULT '#888888' CHECK (color ~ '^#[0-9A-Fa-f]{6}$')
);
COMMENT ON TABLE etiqueta IS 'Etiquetas libres para segmentar contactos.';

CREATE TABLE unidad_educativa (
  id               integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre           text NOT NULL,
  localidad        text,
  departamento_id  smallint REFERENCES departamento(id),
  activa           boolean NOT NULL DEFAULT true,
  UNIQUE (nombre, localidad)
);
COMMENT ON TABLE unidad_educativa IS 'Colegios de procedencia (H10 del documento 06). Se alimenta al importar, vía alias (RN-43).';

CREATE TABLE medio_conocimiento (
  id      smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre  text NOT NULL UNIQUE,
  activo  boolean NOT NULL DEFAULT true
);
COMMENT ON TABLE medio_conocimiento IS 'Cómo conoció la universidad, según la persona (atribución declarada).';

-- =====================================================================
-- 2. Usuarios y configuración
-- =====================================================================

CREATE TABLE usuario (
  id                     integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre                 text NOT NULL,
  email                  text NOT NULL UNIQUE,
  hash_contrasena        text NOT NULL,
  rol                    text NOT NULL CHECK (rol IN ('operador', 'administradora', 'admin_tecnico')),
  activo                 boolean NOT NULL DEFAULT true,
  recibe_asignaciones    boolean NOT NULL DEFAULT true,
  tope_conversaciones    smallint CHECK (tope_conversaciones BETWEEN 1 AND 50),
  estado_disponibilidad  text NOT NULL DEFAULT 'desconectado'
                         CHECK (estado_disponibilidad IN ('disponible', 'pausa', 'desconectado')),
  estado_cambiado_en     timestamptz NOT NULL DEFAULT now(),
  ultima_senal_en        timestamptz,
  ultima_asignacion_en   timestamptz,
  creado_en              timestamptz NOT NULL DEFAULT now(),
  actualizado_en         timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE usuario IS 'Personas que usan el CRM.';
COMMENT ON COLUMN usuario.tope_conversaciones IS 'Tope propio; si es NULL se usa el parámetro asignacion.tope_por_operador (RN-01).';
COMMENT ON COLUMN usuario.ultima_senal_en IS 'Última señal de vida de la sesión (heartbeat). Elegible si es de hace menos de 2 min (RN-01).';
COMMENT ON COLUMN usuario.ultima_asignacion_en IS 'Base de la rotación: recibe primero quien lleva más tiempo sin asignación (RN-03).';
CREATE TRIGGER trg_usuario_actualizado BEFORE UPDATE ON usuario FOR EACH ROW EXECUTE FUNCTION fn_actualizado_en();

CREATE TABLE usuario_estado_historial (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  usuario_id  integer NOT NULL REFERENCES usuario(id),
  estado      text NOT NULL CHECK (estado IN ('disponible', 'pausa', 'desconectado')),
  desde       timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE usuario_estado_historial IS 'Cambios de disponibilidad (HU-05). Permite medir tiempo disponible por operador.';
CREATE INDEX ix_usuario_estado_hist ON usuario_estado_historial (usuario_id, desde);

CREATE TABLE usuario_sede (
  usuario_id  integer  NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
  sede_id     smallint NOT NULL REFERENCES sede(id),
  creado_en   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (usuario_id, sede_id)
);
CREATE INDEX ix_usuario_sede_sede ON usuario_sede (sede_id);
COMMENT ON TABLE usuario_sede IS 'Equipo responsable de cada sede (RN-80): los operadores que reciben primero sus conversaciones y trabajan sus bases. Un operador puede cubrir varias sedes.';

CREATE TABLE parametro (
  clave            text PRIMARY KEY,
  valor            jsonb NOT NULL,
  descripcion      text NOT NULL,
  actualizado_por  integer REFERENCES usuario(id),
  actualizado_en   timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE parametro IS 'Parámetros configurables (sección 6 de la especificación).';

CREATE TABLE horario_atencion (
  id           smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dia_semana   smallint NOT NULL CHECK (dia_semana BETWEEN 1 AND 7),
  hora_inicio  time NOT NULL,
  hora_fin     time NOT NULL,
  CHECK (hora_fin > hora_inicio)
);
COMMENT ON TABLE horario_atencion IS 'Franjas de atención humana. dia_semana ISO: 1 = lunes, 7 = domingo. Hora de America/La_Paz.';

CREATE TABLE feriado (
  fecha        date PRIMARY KEY,
  descripcion  text NOT NULL
);
COMMENT ON TABLE feriado IS 'Días sin atención humana aunque sean hábiles.';

CREATE TABLE alias_catalogo (
  id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tipo               text NOT NULL CHECK (tipo IN ('carrera', 'sede', 'linea', 'unidad_educativa', 'medio_conocimiento')),
  texto_normalizado  text NOT NULL,
  ref_id             bigint,
  creado_por         integer REFERENCES usuario(id),
  creado_en          timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tipo, texto_normalizado)
);
COMMENT ON TABLE alias_catalogo IS 'Formas alternativas de escribir un valor de catálogo, aprendidas al importar (RN-43).';
COMMENT ON COLUMN alias_catalogo.ref_id IS 'ID en la tabla del catálogo (carrera, sede, linea, unidad_educativa, medio_conocimiento). NULL = el texto significa "sin valor" (ej. "Otros").';

-- =====================================================================
-- 3. Canales y contactos
-- =====================================================================

CREATE TABLE linea (
  id           smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  canal        text NOT NULL CHECK (canal IN ('whatsapp', 'messenger', 'instagram', 'tiktok')),
  nombre       text NOT NULL,
  numero_e164  text CHECK (numero_e164 ~ '^\+[1-9][0-9]{7,14}$'),
  externo_id   text NOT NULL,
  sede_id      smallint REFERENCES sede(id),
  es_prueba    boolean NOT NULL DEFAULT false,
  activa       boolean NOT NULL DEFAULT true,
  creado_en    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (canal, externo_id)
);
COMMENT ON TABLE linea IS 'Número de WhatsApp, página o cuenta que recibe mensajes (HU-36).';
COMMENT ON COLUMN linea.externo_id IS 'Identificador en Meta: phone_number_id para WhatsApp; page id o IG id para los demás.';
COMMENT ON COLUMN linea.sede_id IS 'Sede asociada a la línea; sirve para deducir la sede de interés cuando el prospecto no la dice.';

CREATE TABLE contacto (
  id                       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre                   text,
  telefono_e164            text UNIQUE CHECK (telefono_e164 ~ '^\+[1-9][0-9]{7,14}$'),
  ci                       text UNIQUE,
  email                    text,
  tipo                     text NOT NULL DEFAULT 'sin_clasificar'
                           CHECK (tipo IN ('sin_clasificar', 'prospecto', 'estudiante', 'tutor', 'otro')),
  sexo                     text CHECK (sexo IN ('femenino', 'masculino', 'prefiere_no_decir')),
  edad_declarada           smallint CHECK (edad_declarada BETWEEN 10 AND 99),
  edad_declarada_en        date,
  fecha_nacimiento         date CHECK (fecha_nacimiento > '1920-01-01'),
  nivel_academico          text CHECK (nivel_academico IN ('colegio', 'bachiller', 'universitario', 'profesional', 'otro')),
  departamento_id          smallint REFERENCES departamento(id),
  localidad                text,
  unidad_educativa_id      integer REFERENCES unidad_educativa(id),
  sin_whatsapp             boolean NOT NULL DEFAULT false,
  consentimiento_marketing boolean NOT NULL DEFAULT false,
  consentimiento_en        timestamptz,
  consentimiento_origen    text,
  baja_marketing_en        timestamptz,
  fusionado_en_id          bigint REFERENCES contacto(id),
  tutor_contacto_id        bigint REFERENCES contacto(id),
  tutor_parentesco         text CHECK (tutor_parentesco IN ('padre', 'madre', 'tutor_legal', 'otro')),
  creado_en                timestamptz NOT NULL DEFAULT now(),
  actualizado_en           timestamptz NOT NULL DEFAULT now(),
  CHECK ((edad_declarada IS NULL) = (edad_declarada_en IS NULL)),
  CHECK (NOT consentimiento_marketing OR consentimiento_en IS NOT NULL),
  CHECK (fusionado_en_id IS NULL OR fusionado_en_id <> id),
  CHECK (tutor_contacto_id IS NULL OR tutor_contacto_id <> id),
  CHECK ((tutor_parentesco IS NULL) = (tutor_contacto_id IS NULL))
);
COMMENT ON TABLE contacto IS 'Una persona real, una sola vez (RN-31).';
COMMENT ON COLUMN contacto.telefono_e164 IS 'Teléfono normalizado E.164 (RN-30). Único.';
COMMENT ON COLUMN contacto.ci IS 'Carnet de identidad normalizado (sin espacios, en mayúsculas). Llega del cruce con inscritos (RN-41).';
COMMENT ON COLUMN contacto.edad_declarada IS 'Edad que dijo la persona; con edad_declarada_en permite calcular la edad actual (RN-33).';
COMMENT ON COLUMN contacto.departamento_id IS 'Departamento de residencia (no la sede de interés, que va en el lead).';
COMMENT ON COLUMN contacto.sin_whatsapp IS 'El número no tiene WhatsApp o es equivocado (dato de una base importada o de una gestión). Se excluye de campañas por WhatsApp (RN-40).';
COMMENT ON COLUMN contacto.fusionado_en_id IS 'Si no es NULL, este contacto fue fusionado en otro y ya no se usa (HU-18).';
COMMENT ON COLUMN contacto.tutor_contacto_id IS 'Padre, madre o tutor de un menor de 18: otro contacto de tipo tutor (RN-35).';
CREATE TRIGGER trg_contacto_actualizado BEFORE UPDATE ON contacto FOR EACH ROW EXECUTE FUNCTION fn_actualizado_en();
CREATE INDEX ix_contacto_nombre_trgm ON contacto USING gin (nombre gin_trgm_ops);

CREATE TABLE contacto_identidad (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contacto_id  bigint NOT NULL REFERENCES contacto(id),
  canal        text NOT NULL CHECK (canal IN ('whatsapp', 'messenger', 'instagram', 'tiktok')),
  externo_id   text NOT NULL,
  nombre_perfil text,
  username     text,
  creado_en    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (canal, externo_id)
);
COMMENT ON TABLE contacto_identidad IS 'Identificador de la persona en cada canal. Une varios canales a un contacto (RN-31).';
COMMENT ON COLUMN contacto_identidad.externo_id IS 'WhatsApp: el BSUID (user_id del webhook), estable aunque la persona oculte su teléfono. Messenger: PSID. Instagram: IGSID.';
COMMENT ON COLUMN contacto_identidad.username IS 'Nombre de usuario de WhatsApp, si la persona lo adoptó.';
COMMENT ON COLUMN contacto_identidad.nombre_perfil IS 'Nombre de perfil que envía el canal; no es un dato confirmado.';
CREATE INDEX ix_identidad_contacto ON contacto_identidad (contacto_id);

CREATE TABLE contacto_etiqueta (
  contacto_id  bigint NOT NULL REFERENCES contacto(id),
  etiqueta_id  integer NOT NULL REFERENCES etiqueta(id),
  PRIMARY KEY (contacto_id, etiqueta_id)
);

-- =====================================================================
-- 4. Campañas
-- =====================================================================

CREATE TABLE campania (
  id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  nombre         text NOT NULL UNIQUE,
  canal          text NOT NULL CHECK (canal IN ('meta_ads', 'tiktok_ads', 'organico', 'feria', 'visita_colegio',
                                         'curso', 'envio_masivo', 'importacion', 'otro')),
  fecha_inicio   date,
  fecha_fin      date,
  presupuesto_bs numeric(12,2) CHECK (presupuesto_bs >= 0),
  descripcion    text,
  activa         boolean NOT NULL DEFAULT true,
  creado_por     integer REFERENCES usuario(id),
  creado_en      timestamptz NOT NULL DEFAULT now(),
  CHECK (fecha_fin IS NULL OR fecha_inicio IS NULL OR fecha_fin >= fecha_inicio)
);
COMMENT ON TABLE campania IS 'Acción de marketing con fechas y presupuesto (HU-38).';

CREATE TABLE campania_anuncio (
  id                  integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  campania_id         integer NOT NULL REFERENCES campania(id),
  plataforma          text NOT NULL CHECK (plataforma IN ('meta', 'tiktok')),
  anuncio_externo_id  text NOT NULL,
  nombre              text,
  UNIQUE (plataforma, anuncio_externo_id)
);
COMMENT ON TABLE campania_anuncio IS 'Anuncios de una campaña. Un mensaje que llega desde un anuncio se atribuye por su ID (RN-23).';

CREATE TABLE campania_contacto (
  campania_id    integer NOT NULL REFERENCES campania(id),
  contacto_id    bigint NOT NULL REFERENCES contacto(id),
  origen         text NOT NULL CHECK (origen IN ('audiencia', 'anuncio', 'manual')),
  agregado_en    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (campania_id, contacto_id)
);
COMMENT ON TABLE campania_contacto IS 'Contactos alcanzados por una campaña nueva: elegidos como audiencia (por ejemplo, por etiqueta de origen), llegados por un anuncio o agregados a mano. Reemplaza las copias de la base en cada Excel.';
CREATE INDEX ix_campania_contacto_contacto ON campania_contacto (contacto_id);

-- =====================================================================
-- 5. Importaciones e inscritos
-- =====================================================================

CREATE TABLE importacion (
  id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tipo               text NOT NULL CHECK (tipo IN ('base_contactos', 'inscritos')),
  nombre_archivo     text NOT NULL,
  campania_id        integer REFERENCES campania(id),
  periodo_id         smallint REFERENCES periodo(id),
  pais_por_defecto   char(2) NOT NULL DEFAULT 'BO' CHECK (pais_por_defecto IN ('BO', 'BR', 'PE', 'AR', 'CL', 'PY')),
  sede_id            smallint REFERENCES sede(id),
  unidad_educativa_id integer REFERENCES unidad_educativa(id),
  responsable        text,
  etiqueta_id        integer REFERENCES etiqueta(id),
  hoja               text,
  fila_encabezado    smallint NOT NULL DEFAULT 1 CHECK (fila_encabezado >= 1),
  columna_inicio     smallint NOT NULL DEFAULT 1 CHECK (columna_inicio >= 1),
  mapeo_columnas     jsonb NOT NULL DEFAULT '{}'::jsonb,
  estado             text NOT NULL DEFAULT 'borrador'
                     CHECK (estado IN ('borrador', 'validada', 'aplicada', 'fallida')),
  filas_total        integer NOT NULL DEFAULT 0,
  filas_nuevas       integer NOT NULL DEFAULT 0,
  filas_actualizadas integer NOT NULL DEFAULT 0,
  filas_error        integer NOT NULL DEFAULT 0,
  creado_por         integer NOT NULL REFERENCES usuario(id),
  creado_en          timestamptz NOT NULL DEFAULT now(),
  aplicada_en        timestamptz,
  CHECK (tipo <> 'base_contactos' OR etiqueta_id IS NOT NULL),
  CHECK (tipo <> 'inscritos' OR periodo_id IS NOT NULL)
);
COMMENT ON TABLE importacion IS 'Una carga de Excel (HU-29, HU-30). Las bases de contactos son materia prima, no historial (RN-47).';
COMMENT ON COLUMN importacion.etiqueta_id IS 'Etiqueta de origen que reciben los contactos de una base (ej. "Base: Beca anticipada nov 2026").';
COMMENT ON COLUMN importacion.mapeo_columnas IS 'Relación columna del archivo → campo del sistema, incluidas uniones de columnas y columnas de historial que se dejan sin importar (RN-47); se reutiliza en la siguiente carga.';
COMMENT ON COLUMN importacion.pais_por_defecto IS 'País para teléfonos sin código de país (RN-30).';
COMMENT ON COLUMN importacion.sede_id IS 'Datos a nivel de archivo (RN-44): sede, colegio y responsable que valen para todas las filas.';

CREATE TABLE importacion_fila (
  id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  importacion_id    bigint NOT NULL REFERENCES importacion(id),
  numero_fila       integer NOT NULL,
  datos_originales  jsonb NOT NULL,
  resultado         text CHECK (resultado IN ('nuevo', 'actualizado', 'sin_cambios', 'duplicado_en_archivo', 'revision', 'error')),
  estado_telefono   text CHECK (estado_telefono IN ('valido', 'probable', 'invalido', 'no_es_telefono', 'vacio')),
  mensaje_error     text,
  contacto_id       bigint REFERENCES contacto(id),
  UNIQUE (importacion_id, numero_fila)
);
COMMENT ON TABLE importacion_fila IS 'Cada fila del archivo con su contenido original, para auditar la importación (RN-40).';

CREATE TABLE inscrito (
  id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  periodo_id         smallint NOT NULL REFERENCES periodo(id),
  ci                 text,
  nombre_completo    text NOT NULL,
  nombre_normalizado text NOT NULL,
  telefono_e164      text CHECK (telefono_e164 ~ '^\+[1-9][0-9]{7,14}$'),
  fecha_nacimiento   date,
  sexo               text CHECK (sexo IN ('femenino', 'masculino', 'prefiere_no_decir')),
  carrera_texto      text,
  carrera_id         integer REFERENCES carrera(id),
  sede_texto         text,
  sede_id            smallint REFERENCES sede(id),
  fecha_inscripcion  date,
  fecha_inscripcion_original text,
  fecha_dudosa       boolean NOT NULL DEFAULT false,
  unidad_educativa_texto text,
  unidad_educativa_id integer REFERENCES unidad_educativa(id),
  localidad          text,
  medio_conocimiento_texto text,
  medio_conocimiento_id smallint REFERENCES medio_conocimiento(id),
  tipo_beca          text,
  importacion_id     bigint NOT NULL REFERENCES importacion(id),
  contacto_id        bigint REFERENCES contacto(id),
  estado_cruce       text NOT NULL DEFAULT 'pendiente'
                     CHECK (estado_cruce IN ('pendiente', 'automatico', 'revision', 'manual', 'sin_coincidencia')),
  metodo_cruce       text CHECK (metodo_cruce IN ('ci', 'telefono', 'nombre_fecha_nacimiento', 'nombre')),
  cruzado_en         timestamptz,
  cruzado_por        integer REFERENCES usuario(id),
  CHECK ((estado_cruce IN ('automatico', 'manual')) = (contacto_id IS NOT NULL))
);
COMMENT ON TABLE inscrito IS 'Inscritos importados del Excel de Plataforma. Uno por CI y periodo o, sin CI, por teléfono, nombre y periodo (RN-42).';
COMMENT ON COLUMN inscrito.ci IS 'Opcional: el informe actual de Plataforma no lo trae (H7 del documento 06).';
COMMENT ON COLUMN inscrito.nombre_normalizado IS 'Nombre sin tildes, signos ni mayúsculas, para cruzar y deduplicar (RN-41, RN-42).';
COMMENT ON COLUMN inscrito.fecha_dudosa IS 'La fecha original estaba fuera del periodo o era ilegible: fecha_inscripcion queda NULL (RN-46).';
-- Unicidad (RN-42): por CI cuando existe; si no, por teléfono + nombre normalizado
CREATE UNIQUE INDEX ux_inscrito_ci ON inscrito (periodo_id, ci) WHERE ci IS NOT NULL;
CREATE UNIQUE INDEX ux_inscrito_sin_ci ON inscrito (periodo_id, coalesce(telefono_e164, ''), nombre_normalizado) WHERE ci IS NULL;
CREATE INDEX ix_inscrito_nombre_trgm ON inscrito USING gin (nombre_normalizado gin_trgm_ops);
COMMENT ON COLUMN inscrito.carrera_texto IS 'Texto original del Excel; carrera_id es la equivalencia en el catálogo.';
CREATE INDEX ix_inscrito_telefono ON inscrito (telefono_e164);
CREATE INDEX ix_inscrito_estado ON inscrito (estado_cruce) WHERE estado_cruce IN ('pendiente', 'revision');

CREATE TABLE inscrito_candidato (
  inscrito_id  bigint NOT NULL REFERENCES inscrito(id),
  contacto_id  bigint NOT NULL REFERENCES contacto(id),
  puntaje      real NOT NULL CHECK (puntaje BETWEEN 0 AND 1),
  motivo       text NOT NULL,
  PRIMARY KEY (inscrito_id, contacto_id)
);
COMMENT ON TABLE inscrito_candidato IS 'Coincidencias dudosas para revisión manual (RN-41 paso 4, HU-31).';

-- =====================================================================
-- 6. Leads
-- =====================================================================

CREATE TABLE lead (
  id                       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contacto_id              bigint NOT NULL REFERENCES contacto(id),
  periodo_id               smallint NOT NULL REFERENCES periodo(id),
  carrera_id               integer REFERENCES carrera(id),
  sede_id                  smallint REFERENCES sede(id),
  etapa                    text NOT NULL DEFAULT 'nuevo'
                           CHECK (etapa IN ('nuevo', 'calificado', 'informado', 'en_seguimiento', 'derivado',
                                            'inscrito', 'perdido', 'en_espera')),
  etapa_cambiada_en        timestamptz NOT NULL DEFAULT now(),
  motivo_perdida_id        smallint REFERENCES motivo_perdida(id),
  motivo_perdida_detalle   text,
  campania_origen_id       integer REFERENCES campania(id),
  canal_origen             text CHECK (canal_origen IN ('whatsapp', 'messenger', 'instagram', 'tiktok', 'importacion', 'manual')),
  linea_origen_id          smallint REFERENCES linea(id),
  modalidad                text CHECK (modalidad IN ('presencial', 'semipresencial', 'virtual')),
  medio_conocimiento_id    smallint REFERENCES medio_conocimiento(id),
  operador_ultimo_id       integer REFERENCES usuario(id),
  intencion_inscripcion_en timestamptz,
  inscrito_id              bigint UNIQUE REFERENCES inscrito(id),
  creado_en                timestamptz NOT NULL DEFAULT now(),
  UNIQUE (contacto_id, periodo_id),
  CHECK (etapa <> 'perdido' OR motivo_perdida_id IS NOT NULL),
  CHECK ((etapa = 'inscrito') = (inscrito_id IS NOT NULL)),
  CHECK (etapa NOT IN ('calificado', 'informado', 'derivado') OR (carrera_id IS NOT NULL AND sede_id IS NOT NULL))
);
COMMENT ON TABLE lead IS 'Interés de un contacto en estudiar en un periodo. Uno por contacto y periodo (RN-20).';
COMMENT ON COLUMN lead.carrera_id IS 'Carrera de interés principal; las demás van en lead_interes.';
COMMENT ON COLUMN lead.campania_origen_id IS 'Primer contacto del periodo (RN-23).';
COMMENT ON COLUMN lead.intencion_inscripcion_en IS 'Primera vez que expresó intención de inscribirse: la detecta la IA (RN-72) o la marca el operador en la ficha (RN-83).';
CREATE INDEX ix_lead_periodo_etapa ON lead (periodo_id, etapa);
CREATE INDEX ix_lead_carrera_sede ON lead (carrera_id, sede_id);

CREATE TABLE lead_interes (
  lead_id     bigint NOT NULL REFERENCES lead(id),
  carrera_id  integer NOT NULL REFERENCES carrera(id),
  sede_id     smallint REFERENCES sede(id),
  creado_en   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (lead_id, carrera_id)
);
COMMENT ON TABLE lead_interes IS 'Carreras de interés adicionales a la principal (RN-20).';

CREATE TABLE lead_etapa_historial (
  id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  lead_id         bigint NOT NULL REFERENCES lead(id),
  etapa_anterior  text,
  etapa_nueva     text NOT NULL,
  origen          text NOT NULL CHECK (origen IN ('manual', 'sistema', 'ia')),
  usuario_id      integer REFERENCES usuario(id),
  creado_en       timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE lead_etapa_historial IS 'Cada cambio de etapa (HU-16). Base del embudo y de los tiempos entre etapas.';
CREATE INDEX ix_lead_hist_lead ON lead_etapa_historial (lead_id, creado_en);

CREATE TABLE gestion (
  id                   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contacto_id          bigint NOT NULL REFERENCES contacto(id),
  lead_id              bigint REFERENCES lead(id),
  campania_id          integer REFERENCES campania(id),
  tipo                 text NOT NULL CHECK (tipo IN ('llamada', 'mensaje', 'envio_masivo', 'visita')),
  resultado            text NOT NULL CHECK (resultado IN ('enviado', 'no_tiene_whatsapp', 'no_contesta', 'apagado',
                                                          'numero_equivocado', 'interesado', 'no_interesado',
                                                          'volver_a_contactar', 'inscrito', 'otro')),
  ocurrida_en          timestamptz NOT NULL,
  proximo_contacto_en  timestamptz,
  usuario_id           integer REFERENCES usuario(id),
  proposito            text NOT NULL DEFAULT 'seguimiento'
                       CHECK (proposito IN ('seguimiento', 'base_datos', 'campania', 'recuperacion', 'otro')),
  nota                 text,
  origen               text NOT NULL DEFAULT 'manual' CHECK (origen IN ('manual', 'sistema')),
  creado_en            timestamptz NOT NULL DEFAULT now(),
  CHECK (resultado <> 'volver_a_contactar' OR proximo_contacto_en IS NOT NULL)
);
COMMENT ON TABLE gestion IS 'Acciones de seguimiento fuera del chat: llamadas, mensajes, envíos masivos, visitas (RN-45, HU-40). Empiezan el día que el CRM entra en uso; no se importan (RN-47).';
COMMENT ON COLUMN gestion.resultado IS '"inscrito" es una señal del operador; la inscripción se confirma solo con el cruce (RN-41).';
COMMENT ON COLUMN gestion.proposito IS 'Para qué se hizo (RN-83): seguimiento de un interesado, contacto a una base importada, campaña, recuperación de un perdido o en espera, u otro. La interfaz lo propone según el contexto.';
CREATE INDEX ix_gestion_contacto ON gestion (contacto_id, ocurrida_en DESC);
CREATE INDEX ix_gestion_usuario_fecha ON gestion (usuario_id, ocurrida_en);

CREATE TABLE jornada (
  id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  usuario_id             integer NOT NULL REFERENCES usuario(id),
  fecha                  date NOT NULL,
  sede_id                smallint REFERENCES sede(id),
  comentarios_recibidos  integer NOT NULL DEFAULT 0 CHECK (comentarios_recibidos >= 0),
  otros_recibidos        integer NOT NULL DEFAULT 0 CHECK (otros_recibidos >= 0),
  observaciones          text,
  creado_en              timestamptz NOT NULL DEFAULT now(),
  actualizado_en         timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ux_jornada ON jornada (usuario_id, fecha, coalesce(sede_id, 0));
COMMENT ON TABLE jornada IS 'Lo que el operador agrega al cerrar su jornada y el CRM no puede contar solo: comentarios de las páginas (hasta HU-43), otros canales y observaciones (RN-84). Todo lo demás del informe diario se calcula.';
CREATE TRIGGER trg_jornada_actualizado BEFORE UPDATE ON jornada FOR EACH ROW EXECUTE FUNCTION fn_actualizado_en();
CREATE INDEX ix_gestion_pendiente ON gestion (usuario_id, proximo_contacto_en) WHERE resultado = 'volver_a_contactar';

-- =====================================================================
-- 7. Conversaciones y mensajes
-- =====================================================================

CREATE TABLE media (
  id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  mime_tipo         text NOT NULL,
  tamano_bytes      bigint CHECK (tamano_bytes >= 0),
  sha256            text,
  ruta_almacenamiento text NOT NULL,
  externo_media_id  text,
  nombre_archivo    text,
  creado_en         timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE media IS 'Archivos (imágenes, audios, documentos) guardados por el sistema, recibidos o enviados.';
COMMENT ON COLUMN media.ruta_almacenamiento IS 'Ruta en el almacenamiento propio (disco o S3 compatible); no la URL temporal de Meta.';

CREATE TABLE conversacion (
  id                            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contacto_id                   bigint NOT NULL REFERENCES contacto(id),
  linea_id                      smallint NOT NULL REFERENCES linea(id),
  lead_id                       bigint REFERENCES lead(id),
  estado                        text NOT NULL DEFAULT 'en_cola'
                                CHECK (estado IN ('en_cola', 'asignada', 'en_atencion', 'esperando_prospecto', 'cerrada')),
  prioridad                     smallint NOT NULL DEFAULT 0 CHECK (prioridad IN (0, 1)),
  operador_id                   integer REFERENCES usuario(id),
  abierta_en                    timestamptz NOT NULL DEFAULT now(),
  asignada_en                   timestamptz,
  primera_respuesta_en          timestamptz,
  primera_respuesta_vence_en    timestamptz,
  ultimo_entrante_en            timestamptz,
  ultimo_saliente_en            timestamptz,
  cerrada_en                    timestamptz,
  motivo_cierre                 text CHECK (motivo_cierre IN ('resuelta', 'derivada', 'sin_respuesta', 'no_aplica', 'duplicada')),
  cerrada_por                   integer REFERENCES usuario(id),
  abierta_fuera_de_horario      boolean NOT NULL DEFAULT false,
  referral_anuncio_id           text,
  reasignaciones                smallint NOT NULL DEFAULT 0,
  resumen_ia                    text,
  estado_ficha                  jsonb NOT NULL DEFAULT '{}'::jsonb,
  CHECK ((estado = 'cerrada') = (cerrada_en IS NOT NULL AND motivo_cierre IS NOT NULL)),
  CHECK (estado NOT IN ('asignada', 'en_atencion', 'esperando_prospecto') OR operador_id IS NOT NULL),
  CHECK (estado <> 'en_cola' OR operador_id IS NULL)
);
COMMENT ON TABLE conversacion IS 'Episodio de atención entre un contacto y una línea (RN-12 a RN-16).';
COMMENT ON COLUMN conversacion.prioridad IS '0 = normal, 1 = alta. La cola atiende primero la alta (RN-07).';
COMMENT ON COLUMN conversacion.primera_respuesta_vence_en IS 'Momento en que vence la primera respuesta, calculado en horario de atención (RN-05).';
COMMENT ON COLUMN conversacion.ultimo_entrante_en IS 'Último mensaje del prospecto: controla la ventana de 24 h (RN-16) y el cierre por inactividad (RN-15).';
COMMENT ON COLUMN conversacion.estado_ficha IS 'Estado de la ficha conversacional: evasivas por campo y si ya se envió el registro rápido (RN-75).';
COMMENT ON COLUMN conversacion.referral_anuncio_id IS 'ID del anuncio de Meta que originó la conversación, si llegó por un anuncio (RN-23).';
-- Una sola conversación abierta por contacto y línea (RN-12)
CREATE UNIQUE INDEX ux_conversacion_abierta ON conversacion (contacto_id, linea_id) WHERE estado <> 'cerrada';
-- Cola (RN-07) y bandeja del operador (HU-01)
CREATE INDEX ix_conversacion_cola ON conversacion (prioridad DESC, abierta_en) WHERE estado = 'en_cola';
CREATE INDEX ix_conversacion_operador ON conversacion (operador_id, estado) WHERE estado <> 'cerrada';
-- Temporizadores (RN-05, RN-15)
CREATE INDEX ix_conversacion_vence ON conversacion (primera_respuesta_vence_en) WHERE estado = 'asignada';
CREATE INDEX ix_conversacion_inactiva ON conversacion (ultimo_entrante_en) WHERE estado = 'esperando_prospecto';
CREATE INDEX ix_conversacion_contacto ON conversacion (contacto_id, abierta_en DESC);

CREATE TABLE conversacion_asignacion (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  conversacion_id  bigint NOT NULL REFERENCES conversacion(id),
  usuario_id       integer NOT NULL REFERENCES usuario(id),
  motivo           text NOT NULL CHECK (motivo IN ('rotacion', 'continuidad', 'toma', 'transferencia',
                                                   'reasignacion_tiempo', 'administradora', 'desborde')),
  asignado_por     integer REFERENCES usuario(id),
  inicio           timestamptz NOT NULL DEFAULT now(),
  fin              timestamptz,
  motivo_fin       text CHECK (motivo_fin IN ('cierre', 'transferencia', 'reasignacion_tiempo', 'desconexion', 'administradora')),
  CHECK (fin IS NULL OR fin >= inicio)
);
COMMENT ON TABLE conversacion_asignacion IS 'Historial de quién atendió cada conversación y por qué (HU-11). asignado_por es NULL cuando asignó el sistema.';
CREATE UNIQUE INDEX ux_asignacion_vigente ON conversacion_asignacion (conversacion_id) WHERE fin IS NULL;
CREATE INDEX ix_asignacion_usuario ON conversacion_asignacion (usuario_id, inicio);

CREATE TABLE mensaje (
  id                   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  conversacion_id      bigint NOT NULL REFERENCES conversacion(id),
  direccion            text NOT NULL CHECK (direccion IN ('entrante', 'saliente', 'interna')),
  autor_tipo           text NOT NULL CHECK (autor_tipo IN ('prospecto', 'operador', 'ia', 'sistema', 'app')),
  autor_usuario_id     integer REFERENCES usuario(id),
  tipo                 text NOT NULL DEFAULT 'texto'
                       CHECK (tipo IN ('texto', 'imagen', 'audio', 'video', 'documento', 'sticker', 'ubicacion',
                                       'contactos', 'interactivo', 'plantilla', 'reaccion', 'otro')),
  texto                text,
  media_id             bigint REFERENCES media(id),
  articulo_version_id  bigint,
  externo_id           text,
  estado_entrega       text NOT NULL DEFAULT 'pendiente'
                       CHECK (estado_entrega IN ('recibido', 'pendiente', 'enviado', 'entregado', 'leido', 'fallido')),
  error_detalle        text,
  lote_id              uuid,
  creado_en            timestamptz NOT NULL DEFAULT now(),
  entregado_en         timestamptz,
  leido_en             timestamptz,
  payload              jsonb,
  CHECK (direccion <> 'entrante' OR autor_tipo = 'prospecto'),
  CHECK (direccion <> 'interna' OR (autor_tipo = 'operador' AND externo_id IS NULL)),
  CHECK (autor_tipo <> 'operador' OR autor_usuario_id IS NOT NULL),
  CHECK (autor_tipo <> 'app' OR (direccion = 'saliente' AND autor_usuario_id IS NULL))
);
COMMENT ON TABLE mensaje IS 'Mensajes entrantes, salientes y notas internas (dirección "interna", HU-09).';
COMMENT ON COLUMN mensaje.autor_tipo IS 'app: respuesta enviada desde la app WhatsApp Business o un dispositivo vinculado (coexistencia, RN-19); no se sabe qué persona la escribió.';
COMMENT ON COLUMN mensaje.externo_id IS 'ID del mensaje en Meta (wamid). Único: evita duplicados por reintentos (RN-17).';
COMMENT ON COLUMN mensaje.lote_id IS 'Agrupa los mensajes de una ráfaga (RN-10).';
COMMENT ON COLUMN mensaje.articulo_version_id IS 'Versión del artículo del repositorio usada en el mensaje (RN-21, RN-62).';
COMMENT ON COLUMN mensaje.payload IS 'Contenido original recibido de Meta, para depuración.';
CREATE UNIQUE INDEX ux_mensaje_externo ON mensaje (externo_id) WHERE externo_id IS NOT NULL;
CREATE INDEX ix_mensaje_conversacion ON mensaje (conversacion_id, creado_en);

-- =====================================================================
-- 8. Derivaciones
-- =====================================================================

CREATE TABLE derivacion (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  conversacion_id  bigint NOT NULL REFERENCES conversacion(id),
  contacto_id      bigint NOT NULL REFERENCES contacto(id),
  lead_id          bigint REFERENCES lead(id),
  unidad           text NOT NULL DEFAULT 'plataforma' CHECK (unidad IN ('plataforma', 'contabilidad', 'otra')),
  tipo             text NOT NULL CHECK (tipo IN ('inscripcion', 'documentacion', 'factura', 'pago_exterior')),
  datos            jsonb NOT NULL,
  estado           text NOT NULL DEFAULT 'pendiente_envio'
                   CHECK (estado IN ('pendiente_envio', 'enviada', 'confirmada', 'vencida', 'cancelada')),
  creada_por       integer NOT NULL REFERENCES usuario(id),
  creada_en        timestamptz NOT NULL DEFAULT now(),
  enviada_en       timestamptz,
  vence_en         timestamptz,
  confirmada_en    timestamptz,
  confirmada_por   integer REFERENCES usuario(id),
  nota             text,
  CHECK (estado = 'pendiente_envio' OR estado = 'cancelada' OR enviada_en IS NOT NULL),
  CHECK (estado <> 'confirmada' OR confirmada_en IS NOT NULL)
);
COMMENT ON TABLE derivacion IS 'Caso enviado a otra unidad (RN-50 a RN-53).';
COMMENT ON COLUMN derivacion.datos IS 'Datos mínimos según el tipo (RN-51), copiados al momento de derivar.';
COMMENT ON COLUMN derivacion.vence_en IS 'enviada_en + plazo en horas hábiles (RN-52).';
CREATE INDEX ix_derivacion_pendiente ON derivacion (vence_en) WHERE estado = 'enviada';

-- =====================================================================
-- 9. Repositorio de conocimiento
-- =====================================================================

CREATE TABLE articulo (
  id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tipo               text NOT NULL CHECK (tipo IN ('ficha_carrera', 'promocion', 'sede', 'guion', 'procedimiento')),
  titulo             text NOT NULL,
  atajo              text CHECK (atajo ~ '^[a-z0-9_-]{2,40}$'),
  carrera_id         integer REFERENCES carrera(id),
  sede_id            smallint REFERENCES sede(id),
  estado             text NOT NULL DEFAULT 'borrador' CHECK (estado IN ('borrador', 'publicado', 'archivado')),
  vigente_desde      timestamptz NOT NULL DEFAULT now(),
  vigente_hasta      timestamptz,
  responsable_id     integer NOT NULL REFERENCES usuario(id),
  version_actual_id  bigint,
  creado_en          timestamptz NOT NULL DEFAULT now(),
  actualizado_en     timestamptz NOT NULL DEFAULT now(),
  CHECK (tipo <> 'promocion' OR vigente_hasta IS NOT NULL),
  CHECK (vigente_hasta IS NULL OR vigente_hasta > vigente_desde)
);
COMMENT ON TABLE articulo IS 'Ficha del repositorio de conocimiento (HU-20, HU-21).';
COMMENT ON COLUMN articulo.atajo IS 'Atajo para insertar con "/" en el chat. Único entre publicados (RN-63).';
COMMENT ON COLUMN articulo.vigente_hasta IS 'Pasada esta fecha el artículo deja de mostrarse (RN-61). Obligatoria en promociones.';
CREATE UNIQUE INDEX ux_articulo_atajo_publicado ON articulo (atajo) WHERE estado = 'publicado' AND atajo IS NOT NULL;
CREATE INDEX ix_articulo_vigente ON articulo (estado, vigente_hasta);
CREATE INDEX ix_articulo_titulo_trgm ON articulo USING gin (titulo gin_trgm_ops);
CREATE TRIGGER trg_articulo_actualizado BEFORE UPDATE ON articulo FOR EACH ROW EXECUTE FUNCTION fn_actualizado_en();

CREATE TABLE articulo_version (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  articulo_id  bigint NOT NULL REFERENCES articulo(id),
  numero       integer NOT NULL CHECK (numero >= 1),
  contenido    text NOT NULL,
  creado_por   integer NOT NULL REFERENCES usuario(id),
  creado_en    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (articulo_id, numero)
);
COMMENT ON TABLE articulo_version IS 'Versiones del contenido de un artículo (RN-62). Contenido en Markdown.';

ALTER TABLE articulo
  ADD CONSTRAINT fk_articulo_version_actual FOREIGN KEY (version_actual_id)
  REFERENCES articulo_version(id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE mensaje
  ADD CONSTRAINT fk_mensaje_articulo_version FOREIGN KEY (articulo_version_id) REFERENCES articulo_version(id);

CREATE TABLE articulo_media (
  articulo_version_id  bigint NOT NULL REFERENCES articulo_version(id),
  media_id             bigint NOT NULL REFERENCES media(id),
  orden                smallint NOT NULL DEFAULT 1,
  PRIMARY KEY (articulo_version_id, media_id)
);
COMMENT ON TABLE articulo_media IS 'Imágenes o documentos que acompañan una versión del artículo.';

CREATE TABLE articulo_fragmento (
  id                   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  articulo_version_id  bigint NOT NULL REFERENCES articulo_version(id),
  orden                smallint NOT NULL,
  texto                text NOT NULL,
  embedding            vector(768),
  modelo_embedding     text,
  UNIQUE (articulo_version_id, orden)
);
COMMENT ON TABLE articulo_fragmento IS 'Fragmentos del artículo con su embedding para la búsqueda semántica (RAG) de la IA.';
COMMENT ON COLUMN articulo_fragmento.embedding IS 'Vector de 768 dimensiones (Gemini embeddings con output_dimensionality=768). Cambiar el modelo implica recalcular.';
CREATE INDEX ix_fragmento_embedding ON articulo_fragmento USING hnsw (embedding vector_cosine_ops);

-- =====================================================================
-- 10. IA
-- =====================================================================

CREATE TABLE ia_ejecucion (
  id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tipo                  text NOT NULL CHECK (tipo IN ('sugerencia', 'respuesta_auto', 'extraccion_ficha', 'resumen', 'clasificacion')),
  conversacion_id       bigint NOT NULL REFERENCES conversacion(id),
  mensaje_disparador_id bigint REFERENCES mensaje(id),
  mensaje_generado_id   bigint REFERENCES mensaje(id),
  proveedor             text NOT NULL,
  modelo                text NOT NULL,
  articulo_version_ids  bigint[] NOT NULL DEFAULT '{}',
  resultado             jsonb NOT NULL,
  tokens_entrada        integer,
  tokens_salida         integer,
  latencia_ms           integer,
  decision              text NOT NULL DEFAULT 'pendiente'
                        CHECK (decision IN ('pendiente', 'aceptada', 'editada', 'descartada', 'automatica', 'error')),
  decidido_por          integer REFERENCES usuario(id),
  creado_en             timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE ia_ejecucion IS 'Cada uso de la IA y lo que hizo el humano con el resultado (RN-76).';
COMMENT ON COLUMN ia_ejecucion.resultado IS 'Salida estructurada: texto sugerido, campos extraídos con su confianza, resumen o clasificación.';
CREATE INDEX ix_ia_conversacion ON ia_ejecucion (conversacion_id, creado_en);

-- =====================================================================
-- 11. Auditoría
-- =====================================================================

CREATE TABLE auditoria (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  usuario_id  integer REFERENCES usuario(id),
  accion      text NOT NULL,
  entidad     text NOT NULL,
  entidad_id  text,
  detalle     jsonb NOT NULL DEFAULT '{}'::jsonb,
  ip          inet,
  creado_en   timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE auditoria IS 'Bitácora inmutable de acciones sensibles (HU-39, RN-91). usuario_id NULL = acción del sistema.';
COMMENT ON COLUMN auditoria.accion IS 'Ej.: conversacion.tomar, conversacion.transferir, lead.cambiar_etapa, contacto.fusionar, exportacion.crear.';
CREATE INDEX ix_auditoria_fecha ON auditoria (creado_en);
CREATE INDEX ix_auditoria_entidad ON auditoria (entidad, entidad_id);

CREATE OR REPLACE FUNCTION crm.fn_auditoria_inmutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'La bitácora de auditoría no se puede modificar ni borrar (RN-91)';
END $$;
CREATE TRIGGER trg_auditoria_inmutable BEFORE UPDATE OR DELETE ON auditoria
  FOR EACH ROW EXECUTE FUNCTION fn_auditoria_inmutable();

-- =====================================================================
-- 12. Vistas de reporte (Metabase lee solo estas, RN-90)
-- =====================================================================

-- Sin datos personales: apta para reportes agregados.
CREATE VIEW rpt_lead AS
SELECT
  l.id                                   AS lead_id,
  p.codigo                               AS periodo,
  l.etapa,
  ca.nombre                              AS carrera,
  ca.area                                AS area,
  s.nombre                               AS sede,
  c.sexo,
  fn_rango_edad(fn_edad_actual(c.fecha_nacimiento, c.edad_declarada, c.edad_declarada_en)) AS rango_edad,
  c.nivel_academico,
  d.nombre                               AS departamento_residencia,
  l.canal_origen,
  li.nombre                              AS linea_origen,
  cp.nombre                              AS campania_origen,
  u.nombre                               AS operador_ultimo,
  mp.nombre                              AS motivo_perdida,
  l.modalidad,
  mc.nombre                              AS medio_conocimiento,
  ue.nombre                              AS colegio,
  ue.localidad                           AS localidad_colegio,
  (l.etapa = 'inscrito')                 AS inscrito,
  (c.nombre IS NOT NULL AND l.sede_id IS NOT NULL AND l.carrera_id IS NOT NULL
   AND c.sexo IS NOT NULL
   AND (c.fecha_nacimiento IS NOT NULL OR c.edad_declarada IS NOT NULL)) AS ficha_completa,
  l.creado_en,
  (l.creado_en AT TIME ZONE 'America/La_Paz')::date AS fecha_creacion_bo
FROM lead l
JOIN contacto c          ON c.id = l.contacto_id
JOIN periodo p           ON p.id = l.periodo_id
LEFT JOIN carrera ca     ON ca.id = l.carrera_id
LEFT JOIN sede s         ON s.id = l.sede_id
LEFT JOIN departamento d ON d.id = c.departamento_id
LEFT JOIN linea li       ON li.id = l.linea_origen_id
LEFT JOIN campania cp    ON cp.id = l.campania_origen_id
LEFT JOIN usuario u      ON u.id = l.operador_ultimo_id
LEFT JOIN motivo_perdida mp ON mp.id = l.motivo_perdida_id
LEFT JOIN medio_conocimiento mc ON mc.id = l.medio_conocimiento_id
LEFT JOIN unidad_educativa ue ON ue.id = c.unidad_educativa_id
WHERE c.fusionado_en_id IS NULL;
COMMENT ON VIEW rpt_lead IS 'Embudo y perfil del prospecto, sin datos personales (HU-32).';

CREATE VIEW rpt_conversacion AS
SELECT
  cv.id                                  AS conversacion_id,
  li.nombre                              AS linea,
  s.nombre                               AS sede_linea,
  se.nombre                              AS sede_atencion,
  EXISTS (SELECT 1 FROM conversacion_asignacion ca
          WHERE ca.conversacion_id = cv.id AND ca.motivo = 'desborde') AS hubo_desborde,
  EXISTS (SELECT 1 FROM mensaje m
          WHERE m.conversacion_id = cv.id AND m.autor_tipo = 'app')     AS respondida_desde_app,
  cv.estado,
  cv.motivo_cierre,
  u.nombre                               AS operador,
  cv.abierta_fuera_de_horario,
  cv.reasignaciones,
  (cv.referral_anuncio_id IS NOT NULL)   AS desde_anuncio,
  cv.abierta_en,
  (cv.abierta_en AT TIME ZONE 'America/La_Paz')::date AS fecha_bo,
  extract(hour FROM cv.abierta_en AT TIME ZONE 'America/La_Paz')::int AS hora_bo,
  extract(epoch FROM (cv.primera_respuesta_en - cv.asignada_en))::int AS seg_primera_respuesta,
  extract(epoch FROM (cv.cerrada_en - cv.abierta_en))::int            AS seg_duracion
FROM conversacion cv
JOIN linea li       ON li.id = cv.linea_id
LEFT JOIN sede s    ON s.id = li.sede_id
LEFT JOIN lead ld   ON ld.id = cv.lead_id
LEFT JOIN sede se   ON se.id = coalesce(li.sede_id, ld.sede_id)
LEFT JOIN usuario u ON u.id = cv.operador_id;
COMMENT ON VIEW rpt_conversacion IS 'Operación y desempeño: tiempos de respuesta, volumen por hora, cierres, desbordes y respuestas desde la app (HU-12, HU-32). sede_atencion: la de la línea o, en líneas sin sede, la de interés del lead (RN-80).';

-- Informe diario de telemarketing (RN-82 a RN-84): una fila por funcionario, sede y día,
-- con las columnas del formato REPORTE_TELEMARKETING de la unidad.

CREATE OR REPLACE FUNCTION crm.fn_operador_conversacion_en(p_conversacion bigint, p_momento timestamptz)
RETURNS integer LANGUAGE sql STABLE AS $$
  -- Quién tenía la conversación en ese momento; si estaba en la cola, quién la recibió después.
  SELECT usuario_id FROM crm.conversacion_asignacion
  WHERE conversacion_id = p_conversacion
  ORDER BY (inicio <= p_momento AND (fin IS NULL OR fin >= p_momento)) DESC,
           (inicio > p_momento) DESC,
           abs(extract(epoch FROM inicio - p_momento))
  LIMIT 1
$$;

CREATE OR REPLACE FUNCTION crm.fn_operador_contacto_en(p_contacto bigint, p_momento timestamptz)
RETURNS integer LANGUAGE sql STABLE AS $$
  SELECT ca.usuario_id
  FROM crm.conversacion_asignacion ca
  JOIN crm.conversacion cv ON cv.id = ca.conversacion_id
  WHERE cv.contacto_id = p_contacto
  ORDER BY (ca.inicio <= p_momento AND (ca.fin IS NULL OR ca.fin >= p_momento)) DESC,
           (ca.inicio > p_momento) DESC,
           abs(extract(epoch FROM ca.inicio - p_momento))
  LIMIT 1
$$;

CREATE VIEW rpt_jornada AS
WITH ev AS (
  -- Mensajes recibidos, por canal
  SELECT (m.creado_en AT TIME ZONE 'America/La_Paz')::date AS fecha,
         fn_operador_conversacion_en(m.conversacion_id, m.creado_en) AS usuario_id,
         NULL::text AS actor, coalesce(li.sede_id, ld.sede_id) AS sede_id,
         CASE li.canal WHEN 'whatsapp' THEN 'rec_whatsapp' WHEN 'messenger' THEN 'rec_messenger'
                       WHEN 'tiktok' THEN 'rec_tiktok' ELSE 'rec_otros' END AS metrica,
         cv.contacto_id AS persona, 1 AS cantidad, NULL::text AS texto
  FROM mensaje m
  JOIN conversacion cv  ON cv.id = m.conversacion_id
  JOIN linea li         ON li.id = cv.linea_id
  LEFT JOIN lead ld     ON ld.id = cv.lead_id
  WHERE m.direccion = 'entrante' AND m.tipo <> 'reaccion'
  UNION ALL
  -- Mensajes enviados en el chat: texto libre = respuesta; plantilla = seguimiento.
  -- La IA y la app se informan en filas propias.
  SELECT (m.creado_en AT TIME ZONE 'America/La_Paz')::date, m.autor_usuario_id,
         CASE m.autor_tipo WHEN 'ia' THEN 'IA (fuera de horario)' WHEN 'app' THEN 'App WhatsApp' END,
         coalesce(li.sede_id, ld.sede_id),
         CASE WHEN m.tipo = 'plantilla' THEN 'env_seguimiento' ELSE 'env_respuesta' END,
         cv.contacto_id, 1, NULL
  FROM mensaje m
  JOIN conversacion cv  ON cv.id = m.conversacion_id
  JOIN linea li         ON li.id = cv.linea_id
  LEFT JOIN lead ld     ON ld.id = cv.lead_id
  WHERE m.direccion = 'saliente' AND m.autor_tipo IN ('operador', 'ia', 'app')
  UNION ALL
  -- Gestiones fuera del chat, según su propósito
  SELECT (g.ocurrida_en AT TIME ZONE 'America/La_Paz')::date, g.usuario_id, NULL, ld.sede_id,
         CASE g.proposito WHEN 'seguimiento' THEN 'env_seguimiento' WHEN 'base_datos' THEN 'env_base'
                          WHEN 'campania' THEN 'env_campania' WHEN 'recuperacion' THEN 'env_recuperacion'
                          ELSE 'env_otros' END,
         g.contacto_id, 1, NULL
  FROM gestion g LEFT JOIN lead ld ON ld.id = g.lead_id
  UNION ALL
  -- Conversaciones pendientes: el último mensaje del día es del prospecto y nadie respondió después
  SELECT u.fecha, fn_operador_conversacion_en(u.conversacion_id, u.ultimo_entrante), NULL, u.sede_id,
         'pendiente', u.contacto_id, 1, NULL
  FROM (
    SELECT cv.id AS conversacion_id, cv.contacto_id, coalesce(li.sede_id, ld.sede_id) AS sede_id,
           (m.creado_en AT TIME ZONE 'America/La_Paz')::date AS fecha,
           max(m.creado_en) FILTER (WHERE m.direccion = 'entrante') AS ultimo_entrante,
           max(m.creado_en) FILTER (WHERE m.direccion = 'saliente' AND m.autor_tipo IN ('operador', 'app')) AS ultima_respuesta
    FROM mensaje m
    JOIN conversacion cv ON cv.id = m.conversacion_id
    JOIN linea li        ON li.id = cv.linea_id
    LEFT JOIN lead ld    ON ld.id = cv.lead_id
    WHERE m.direccion IN ('entrante', 'saliente')
    GROUP BY 1, 2, 3, 4
  ) u
  WHERE u.ultimo_entrante IS NOT NULL AND (u.ultima_respuesta IS NULL OR u.ultima_respuesta < u.ultimo_entrante)
  UNION ALL
  -- Interesados nuevos: primera vez que la persona aparece como lead
  SELECT (ld.creado_en AT TIME ZONE 'America/La_Paz')::date, fn_operador_contacto_en(ld.contacto_id, ld.creado_en),
         NULL, ld.sede_id, 'interesado_nuevo', ld.contacto_id, 1, NULL
  FROM lead ld
  WHERE NOT EXISTS (SELECT 1 FROM lead a WHERE a.contacto_id = ld.contacto_id AND a.creado_en < ld.creado_en)
  UNION ALL
  -- Intención de inscripción
  SELECT (ld.intencion_inscripcion_en AT TIME ZONE 'America/La_Paz')::date,
         fn_operador_contacto_en(ld.contacto_id, ld.intencion_inscripcion_en),
         NULL, ld.sede_id, 'intencion', ld.contacto_id, 1, NULL
  FROM lead ld WHERE ld.intencion_inscripcion_en IS NOT NULL
  UNION ALL
  -- Derivados a asesor (Plataforma)
  SELECT (d.creada_en AT TIME ZONE 'America/La_Paz')::date, d.creada_por, NULL,
         coalesce(ld.sede_id, li.sede_id), 'derivado', d.contacto_id, 1, NULL
  FROM derivacion d
  JOIN conversacion cv ON cv.id = d.conversacion_id
  JOIN linea li        ON li.id = cv.linea_id
  LEFT JOIN lead ld    ON ld.id = d.lead_id
  WHERE d.estado <> 'cancelada'
  UNION ALL
  -- Inscripciones verificadas por el cruce, para quien atendió al lead
  SELECT (h.creado_en AT TIME ZONE 'America/La_Paz')::date, ld.operador_ultimo_id, NULL, ld.sede_id,
         'inscrito', ld.contacto_id, 1, NULL
  FROM lead_etapa_historial h JOIN lead ld ON ld.id = h.lead_id
  WHERE h.etapa_nueva = 'inscrito'
  UNION ALL
  -- Lo que agrega el operador al cerrar la jornada
  SELECT j.fecha, j.usuario_id, NULL, j.sede_id, x.metrica, NULL, x.cantidad, x.texto
  FROM jornada j
  CROSS JOIN LATERAL (VALUES ('rec_comentarios', j.comentarios_recibidos, NULL::text),
                             ('rec_otros', j.otros_recibidos, NULL),
                             ('observacion', 0, j.observaciones)) x(metrica, cantidad, texto)
  WHERE x.cantidad > 0 OR x.texto IS NOT NULL
), filas AS (
  SELECT ev.fecha, ev.usuario_id, coalesce(u.nombre, ev.actor, 'Sin asignar') AS funcionario,
         coalesce(s.nombre, 'Otra') AS sede,
         sum(cantidad) FILTER (WHERE metrica = 'rec_messenger')    AS messenger_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'rec_whatsapp')     AS whatsapp_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'rec_comentarios')  AS comentarios_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'rec_tiktok')       AS tiktok_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'rec_otros')        AS otros_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'env_respuesta')    AS respuestas_a_entrantes,
         sum(cantidad) FILTER (WHERE metrica = 'env_seguimiento')  AS seguimientos_enviados,
         sum(cantidad) FILTER (WHERE metrica = 'env_base')         AS contactos_a_base_de_datos,
         sum(cantidad) FILTER (WHERE metrica = 'env_campania')     AS mensajes_de_campania,
         sum(cantidad) FILTER (WHERE metrica = 'env_recuperacion') AS recuperacion_de_interesados,
         sum(cantidad) FILTER (WHERE metrica = 'env_otros')        AS otros_enviados,
         count(DISTINCT persona) FILTER (WHERE metrica = 'env_respuesta' AND ev.actor IS NULL) AS conversaciones_respondidas,
         count(DISTINCT persona) FILTER (WHERE metrica = 'pendiente')        AS conversaciones_pendientes,
         count(DISTINCT persona) FILTER (WHERE metrica = 'interesado_nuevo') AS interesados_nuevos,
         count(DISTINCT persona) FILTER (WHERE metrica = 'env_seguimiento' AND ev.actor IS NULL) AS interesados_en_seguimiento,
         count(DISTINCT persona) FILTER (WHERE metrica = 'intencion')        AS interesados_con_intencion,
         count(DISTINCT persona) FILTER (WHERE metrica = 'derivado')         AS derivados_a_asesor,
         count(DISTINCT persona) FILTER (WHERE metrica = 'inscrito')         AS inscripciones_verificadas,
         string_agg(texto, ' | ') FILTER (WHERE metrica = 'observacion')     AS observaciones
  FROM ev
  LEFT JOIN usuario u ON u.id = ev.usuario_id
  LEFT JOIN sede s    ON s.id = ev.sede_id
  GROUP BY ev.fecha, ev.usuario_id, coalesce(u.nombre, ev.actor, 'Sin asignar'), coalesce(s.nombre, 'Otra')
)
SELECT f.fecha, f.funcionario, f.sede,
       (SELECT min(h.desde AT TIME ZONE 'America/La_Paz')::time FROM usuario_estado_historial h
        WHERE h.usuario_id = f.usuario_id AND h.estado = 'disponible'
          AND (h.desde AT TIME ZONE 'America/La_Paz')::date = f.fecha) AS hora_inicio,
       (SELECT max(h.desde AT TIME ZONE 'America/La_Paz')::time FROM usuario_estado_historial h
        WHERE h.usuario_id = f.usuario_id AND h.estado = 'desconectado'
          AND (h.desde AT TIME ZONE 'America/La_Paz')::date = f.fecha) AS hora_fin,
       coalesce(f.messenger_recibidos, 0)   AS messenger_recibidos,
       coalesce(f.whatsapp_recibidos, 0)    AS whatsapp_recibidos,
       coalesce(f.comentarios_recibidos, 0) AS comentarios_recibidos,
       coalesce(f.tiktok_recibidos, 0)      AS tiktok_recibidos,
       coalesce(f.otros_recibidos, 0)       AS otros_recibidos,
       coalesce(f.messenger_recibidos, 0) + coalesce(f.whatsapp_recibidos, 0) + coalesce(f.comentarios_recibidos, 0)
         + coalesce(f.tiktok_recibidos, 0) + coalesce(f.otros_recibidos, 0) AS total_recibidos,
       coalesce(f.respuestas_a_entrantes, 0)      AS respuestas_a_entrantes,
       coalesce(f.seguimientos_enviados, 0)       AS seguimientos_enviados,
       coalesce(f.contactos_a_base_de_datos, 0)   AS contactos_a_base_de_datos,
       coalesce(f.mensajes_de_campania, 0)        AS mensajes_de_campania,
       coalesce(f.recuperacion_de_interesados, 0) AS recuperacion_de_interesados,
       coalesce(f.otros_enviados, 0)              AS otros_enviados,
       coalesce(f.respuestas_a_entrantes, 0) + coalesce(f.seguimientos_enviados, 0) + coalesce(f.contactos_a_base_de_datos, 0)
         + coalesce(f.mensajes_de_campania, 0) + coalesce(f.recuperacion_de_interesados, 0) + coalesce(f.otros_enviados, 0) AS total_enviados,
       f.conversaciones_respondidas, f.conversaciones_pendientes, f.interesados_nuevos, f.interesados_en_seguimiento,
       f.interesados_con_intencion, f.derivados_a_asesor, f.inscripciones_verificadas, f.observaciones
FROM filas f;
COMMENT ON VIEW rpt_jornada IS 'Informe diario de telemarketing (RN-82): las columnas y el orden del formato de la unidad, una fila por funcionario, sede y día (hora de Bolivia). La IA, la app y lo no asignado tienen filas propias.';

CREATE VIEW rpt_seguimiento_programado AS
SELECT g.id AS gestion_id, coalesce(u.nombre, 'Sin asignar') AS funcionario, coalesce(s.nombre, 'Otra') AS sede,
       (g.proximo_contacto_en AT TIME ZONE 'America/La_Paz')::date AS fecha_programada,
       EXISTS (SELECT 1 FROM gestion g2
               WHERE g2.contacto_id = g.contacto_id AND g2.id <> g.id
                 AND g2.ocurrida_en >= g.ocurrida_en
                 AND (g2.ocurrida_en AT TIME ZONE 'America/La_Paz')::date <= (g.proximo_contacto_en AT TIME ZONE 'America/La_Paz')::date)
       OR EXISTS (SELECT 1 FROM mensaje m JOIN conversacion cv ON cv.id = m.conversacion_id
                  WHERE cv.contacto_id = g.contacto_id AND m.direccion = 'saliente' AND m.autor_tipo IN ('operador', 'app')
                    AND m.creado_en > g.ocurrida_en
                    AND (m.creado_en AT TIME ZONE 'America/La_Paz')::date <= (g.proximo_contacto_en AT TIME ZONE 'America/La_Paz')::date)
         AS cumplido
FROM gestion g
LEFT JOIN usuario u ON u.id = g.usuario_id
LEFT JOIN lead ld   ON ld.id = g.lead_id
LEFT JOIN sede s    ON s.id = ld.sede_id
WHERE g.proximo_contacto_en IS NOT NULL;
COMMENT ON VIEW rpt_seguimiento_programado IS 'Cumplimiento de seguimiento (RN-82): cada seguimiento programado y si hubo una gestión o un mensaje al contacto hasta el día programado.';

-- =====================================================================
-- 13. Datos iniciales
-- =====================================================================

INSERT INTO departamento (id, codigo, nombre) VALUES
  (1, 'CH', 'Chuquisaca'), (2, 'LP', 'La Paz'),  (3, 'CB', 'Cochabamba'),
  (4, 'OR', 'Oruro'),      (5, 'PT', 'Potosí'),  (6, 'TJ', 'Tarija'),
  (7, 'SC', 'Santa Cruz'), (8, 'BE', 'Beni'),    (9, 'PD', 'Pando');

INSERT INTO medio_conocimiento (nombre) VALUES
  ('Facebook'), ('Instagram'), ('TikTok'), ('WhatsApp'), ('Test vocacional'), ('Visita al colegio'),
  ('Feria'), ('Recomendación'), ('Página web'), ('Otro');

-- Alias vistos en los Excel de ejemplo (RN-43, documento 06): "Otros" no es una carrera
INSERT INTO alias_catalogo (tipo, texto_normalizado) VALUES ('carrera', 'otros');

INSERT INTO motivo_perdida (nombre) VALUES
  ('Costo'), ('Distancia o ubicación'), ('Horario'), ('Eligió otra universidad'),
  ('Carrera no ofertada en su sede'), ('No responde'), ('Postergó sus estudios'), ('Otro');

-- Horario de atención (hora de Bolivia). Lunes a viernes en dos turnos.
-- Sábado y domingo: turnos de fin de semana, horario provisional hasta que se confirme.
INSERT INTO horario_atencion (dia_semana, hora_inicio, hora_fin) VALUES
  (1, '07:45', '22:00'), (2, '07:45', '22:00'), (3, '07:45', '22:00'),
  (4, '07:45', '22:00'), (5, '07:45', '22:00'), (6, '08:00', '12:30'), (7, '08:00', '12:30');

-- Parámetros (sección 6 de la especificación)
INSERT INTO parametro (clave, valor, descripcion) VALUES
  ('asignacion.tope_por_operador',       '8',     'Conversaciones que deben respuesta, por operador (RN-01, RN-02)'),
  ('asignacion.primera_respuesta_min',   '10',    'Minutos hábiles para la primera respuesta antes de reasignar (RN-05)'),
  ('asignacion.continuidad_dias',        '7',     'Días en que un contacto vuelve con su último operador (RN-04)'),
  ('asignacion.desconexion_min',         '15',    'Minutos sin sesión para devolver conversaciones a la cola (RN-08)'),
  ('asignacion.alerta_sin_respuesta_min','15',    'Minutos en en_atencion antes de alertar (HU-14)'),
  ('asignacion.desborde_activo',         'false', 'Si el equipo de la sede no puede atender, la conversación pasa al resto (RN-81). Arranca apagado.'),
  ('rafaga.silencio_seg',                '20',    'Segundos de silencio que cierran un lote de mensajes (RN-10)'),
  ('rafaga.maximo_seg',                  '60',    'Duración máxima de un lote (RN-10)'),
  ('rafaga.max_adjuntos',                '10',    'Adjuntos por lote antes del aviso (RN-11)'),
  ('cierre.inactividad_horas',           '72',    'Horas sin respuesta del prospecto para cerrar (RN-15)'),
  ('derivacion.plazo_horas_habiles',     '24',    'Plazo de confirmación de Plataforma (RN-52)'),
  ('ia.auto_respuesta_en_horario',       'false', 'La IA responde sola en horario de atención (RN-73)'),
  ('ia.auto_respuesta_fuera_horario',    'true',  'La IA responde sola fuera de horario (RN-74)'),
  ('consentimiento.palabras_baja',       '["BAJA", "STOP", "NO MOLESTAR"]', 'Palabras que registran la baja de marketing (RN-34)'),
  ('ia.activa',                          'false', 'Interruptor general de la IA'),
  ('ia.modelo_analisis',                 '"gemini-3.1-flash-lite"', 'Modelo para Analizar y Resumir (confirmar al implementar)'),
  ('ia.modelo_respuesta',                '"gemini-3.5-flash"', 'Modelo para Responder (confirmar al implementar)'),
  ('ia.modelo_embedding',                '"gemini-embedding-001"', 'Modelo de embeddings del repositorio'),
  ('ia.dimension_embedding',             '768',   'Debe coincidir con articulo_fragmento.embedding vector(768)'),
  ('ia.top_k',                           '5',     'Fragmentos recuperados por búsqueda (RN-71)'),
  ('ia.umbral_similitud',                '0.65',  'Similitud mínima para considerar que hay información (RN-71)'),
  ('ia.max_caracteres_respuesta',        '700',   'Largo máximo de una respuesta de la IA');

-- Rol de solo lectura para Metabase (RN-90). La contraseña se define al desplegar.
-- CREATE ROLE metabase_lector LOGIN PASSWORD '...';
-- GRANT USAGE ON SCHEMA crm TO metabase_lector;
-- GRANT SELECT ON crm.rpt_lead, crm.rpt_conversacion TO metabase_lector;
