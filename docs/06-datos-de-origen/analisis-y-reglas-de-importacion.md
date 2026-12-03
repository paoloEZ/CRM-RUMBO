# 06 · Datos de origen: análisis de los Excel y reglas de importación

**CRM de Marketing y Telemarketing** · Versión 0.2 (borrador) · 3 de diciembre de 2026

Se analizaron los cinco Excel de ejemplo entregados el 3 de diciembre: cuatro bases de campañas y un informe de inscritos. **No hay dos archivos con el mismo formato**, y varios hallazgos cambian reglas del diseño. La respuesta tiene dos partes:

1. **Un importador flexible**, que acepta cada archivo como venga: detecta encabezados, recuerda cómo se escribe cada carrera o sede y normaliza teléfonos de varios países. Importa solo lo que describe a la persona y su interés: los Excel son **materia prima para las campañas que vienen**, no un historial a migrar (RN-47). Los historiales se quedan en sus archivos y el CRM arranca limpio.
2. **Una plantilla maestra** ([`plantilla-maestra.xlsx`](plantilla-maestra.xlsx)) para que, mientras se sigan usando Excel, los nuevos lleguen ordenados. Es una propuesta para **después de la demo**.

En los ejemplos de este documento, los teléfonos y nombres están enmascarados.

---

## 1. Inventario

| Archivo | Qué es en realidad | Filas | Columnas útiles | Problemas principales |
|---|---|---|---|---|
| Campaña beca anticipada | Registro de un envío masivo: a quién se le mandó el mensaje | 18 | Teléfono, línea de entrada, fecha, resultado del envío | El "nombre" es el nombre de perfil de WhatsApp: emojis, apodos y, en 3 filas, un número largo en lugar de un nombre |
| Reporte de chats de la misma campaña | Lista de conversaciones del sistema actual | 14 | ID de conversación del sistema actual, línea, resultado | **11 de 14 "teléfonos" no son teléfonos** (ver hallazgo H2); no hay nombres |
| Cursos preuniversitarios | Inscripciones a un curso, con resultado de llamadas | 14 | Nombres, apellidos, teléfono, campus, carrera, correo, modalidad, resultado de la llamada | Teléfonos de tres países; el resultado final ("INSCRITO", "inscrito", "INSCRITO 1/2027") está mezclado en una nota libre; 11 columnas vacías al final |
| Unidad educativa (visita a un colegio) | Seguimiento de estudiantes de un colegio | 7 | Nombre, celular, carrera, tres intentos de mensaje con fecha | Celulares de Brasil **sin código de país**; encabezados repetidos ("Fecha" tres veces); el nombre del colegio está solo en el nombre de la hoja |
| Origen de estudiantes, Ivirgarzama | Informe de inscritos de una sede | 19 | Fecha de inscripción, nombre, celular, colegio y localidad, cómo conoció la universidad, tipo de beca, carrera, fecha de nacimiento | **No tiene CI ni sexo**; la tabla empieza en la fila 7 y la columna B; la sede está en el título; 3 fechas de inscripción con errores |

---

## 2. Hallazgos y decisiones

### H1 · Los teléfonos vienen en seis formatos

| Formato encontrado | Ejemplo (enmascarado) | Dónde | Decisión |
|---|---|---|---|
| Bolivia con 591, como número | `5916xxxxxxx` | Campaña, preuniversitario | Válido: `+5916xxxxxxx` |
| Bolivia sin 591 (8 dígitos) | `7xxxxxxx` | Inscritos | Válido si el país por defecto es Bolivia |
| Brasil con 55 | `5569xxxxxxxxx` | Preuniversitario | Válido |
| Brasil **sin** 55, con espacios | `68 9xxxxxxxx` | Colegio | Válido solo si la importación indica **país por defecto Brasil**; con Bolivia por defecto queda "probable" y va a revisión |
| Perú con 51 | `519xxxxxxxx` | Preuniversitario | Válido. Ojo: un normalizador ingenuo lo confunde con Brasil sin código; la regla verifica primero los códigos de país |
| Inválidos | `5777xxxx`, `68 5xxx xxxx` | Inscritos, colegio | No se importan como teléfono: van a la lista de errores |

**Decisión:** RN-30 se amplía (especificación v0.4). Cada importación declara un **país por defecto** (Bolivia, salvo que se indique otro). Cada teléfono queda con un estado: `válido`, `probable` (requiere confirmación), `inválido`, `no es teléfono` o `vacío`. Solo los válidos se usan para unir contactos automáticamente.

### H2 · Un reporte trae identificadores internos en lugar de teléfonos

En el reporte de chats, 11 de los 14 valores de "Teléfono / WhatsApp" tienen 13 dígitos sin un código de país reconocible. No son números de teléfono. Los otros 3 encajan por casualidad con formatos de Argentina o Brasil, pero vienen de la misma línea de Cochabamba y tienen el mismo largo: casi seguro son también identificadores. En la campaña de beca aparecen números parecidos (14 y 15 dígitos) en lugar del nombre.

Por su forma, parecen identificadores internos de WhatsApp de los que usan las conexiones por WhatsApp Web. Eso refuerza la sospecha, ya anotada en el documento de visión, de que algunas líneas del sistema actual no usan la API oficial. **No se pueden convertir en teléfonos ni cruzar con nada.**

**Decisiones:**
- El importador marca esos valores como `no es teléfono`.
- **Regla de columna:** si más de la mitad de una columna son identificadores, los valores restantes con forma de teléfono también quedan como `probable` y no unen contactos solos.
- Se conservan en la fila original de la importación, para auditoría, pero no crean contactos.

**Relacionado, para el CRM nuevo:** WhatsApp está introduciendo nombres de usuario. Para eso, Meta asigna a cada persona un identificador por portafolio de negocio, el *business-scoped user ID* (BSUID), que llega en todos los webhooks de mensajes, haya activado o no el nombre de usuario la persona ([Meta: BSUID](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids)). Quien adopte un nombre de usuario puede dejar de mostrar su teléfono. Por eso el CRM:
- guarda el BSUID como identidad de WhatsApp en `contacto_identidad`;
- admite contactos sin teléfono;
- une por BSUID cuando el teléfono no llega.

El modelo ya lo permitía; la especificación lo hace explícito (RN-31 v2).

### H3 · El "nombre" muchas veces no es un nombre

En la campaña de beca, los nombres son los de perfil de WhatsApp: emojis, apodos ("Jugueteria", "Leo"), frases y, en tres filas, números de 14 o 15 dígitos. En el preuniversitario, en cambio, nombres y apellidos son reales y vienen en columnas separadas y en mayúsculas.

**Decisión:** al relacionar columnas, el importador distingue **"Nombre de perfil de WhatsApp"** (va a `contacto_identidad.nombre_perfil` y no completa la ficha) de **"Nombre real"** (va a `contacto.nombre`). Permite unir dos columnas (nombres + apellidos) y quita espacios sobrantes. Para comparar, los nombres se normalizan sin tildes, emojis ni signos.

### H4 · Carreras, sedes y líneas escritas de muchas formas

| Concepto | Variantes encontradas |
|---|---|
| Ingeniería de Sistemas | `INGENIERÍA DE SISTEMAS`, `ING. DE SISTEMAS` |
| Medicina Veterinaria y Zootecnia | `VETERINARIA Y ZOOTECNIA`, `MED.VET. Y ZOO` |
| Medicina | `MEDICINA`, `Medicina` |
| Sede Guayaramerín | `Guayaramerín`, `Whatsapp Guayaramerin` (sin tilde, como nombre de línea) |
| Sede Ivirgarzama | `IVIRGARZAMA` (en el título del archivo), `Whatsapp Ivirgarzama` |
| Otros | `Otros` en carrera (no es una carrera), `Campus Florida` (en una nota; confirmado: es un campus de Cochabamba, va al catálogo de sedes como campus) |

**Decisión:** nueva regla RN-43 y tabla `alias_catalogo`. Cada texto se normaliza y se busca primero exacto en el catálogo, luego en los alias ya aprendidos y, si no aparece, se propone el parecido más cercano para que la administradora lo confirme **una sola vez**: queda guardado como alias para las siguientes importaciones. "Otros" y los vacíos quedan sin carrera.

### H5 · Cada archivo arma su tabla a su manera

- **Informe de inscritos:** título y datos de cabecera (sede, responsable) antes de la tabla, que empieza en la fila 7 y la columna B.
- **Colegio:** encabezados repetidos ("Fecha", "Fecha", "Fecha ") y el nombre del colegio solo en el nombre de la hoja.
- **Preuniversitario:** 25 columnas, de las que 11 están vacías.
- **Varios archivos:** espacios de más en los encabezados ("Interés ", "Fecha ").

**Decisión (RN-44):** el importador busca la fila de encabezados automáticamente y deja corregirla; trata los encabezados repetidos por su posición; ignora las columnas vacías. Pide en el formulario de importación los **datos a nivel de archivo**: sede, campaña, colegio, país por defecto, periodo y responsable.

### H6 · El seguimiento está en columnas, no en filas

- **Colegio:** tres intentos de mensaje, cada uno con su fecha y su resultado.
- **Preuniversitario:** el resultado de la llamada ("No contesta", "Apagado", "Inscrito por telemarketing", "Pasará para la 3ra versión") y, aparte, una nota libre con el resultado final.
- **Campaña:** "Se mando el mensaje" o "ENVIADO".

Es decir: los operadores ya registran **gestiones** (llamadas, mensajes, envíos), pero el modelo no tenía dónde guardarlas.

**Decisión (actualizada el 3/12, RN-47):** las gestiones de los Excel **no se importan**. Son historial: quedan en sus archivos como fuente de consulta. Del seguimiento solo se aprovecha lo que describe al contacto hoy: si una columna dice que el número no tiene WhatsApp o es equivocado, el contacto queda marcado como `sin_whatsapp` y se excluye de campañas por WhatsApp.

La entidad **`gestion`** (RN-45, HU-40) existe para lo que viene: desde el primer día de uso, el operador registra cada llamada, mensaje, envío o visita desde la ficha, con un resultado de una lista fija (`enviado`, `no_tiene_whatsapp`, `no_contesta`, `apagado`, `numero_equivocado`, `interesado`, `no_interesado`, `volver_a_contactar`, `inscrito`, `otro`).

### H7 · El informe de inscritos no tiene CI ni sexo

El diseño suponía que Plataforma entregaría el CI. El ejemplo no lo trae, ni el sexo. En cambio trae datos que no esperábamos y que valen mucho para marketing: **fecha de nacimiento, colegio y localidad, cómo conoció la universidad y tipo de beca**.

**Decisiones:**
- **RN-41 v2 (cruce):**
    1. CI, si viene;
    2. teléfono válido;
    3. nombre normalizado + fecha de nacimiento, si el contacto la tiene (coincidencia fuerte);
    4. nombre parecido + carrera y sede → candidato para revisión manual.
- **RN-42 v2 (inscrito único):** por CI y periodo; si no hay CI, por teléfono + nombre normalizado + periodo.
- **Campos nuevos en `inscrito`:** colegio (texto original y enlace al catálogo), localidad, cómo conoció, tipo de beca, responsable, y la fecha de inscripción original con marca de "dudosa".
- **Nos adaptamos al formato de Plataforma:** no se les pide cambios. El importador lee su informe tal como llega. Una administradora solicitará que incluyan el CI; mientras no llegue, el cruce se apoya en el teléfono (segunda opción) y en nombre + fecha de nacimiento. El sexo no depende de Plataforma: lo captura marketing en la conversación (documento 03).

### H8 · Fechas con errores

En el informe de inscritos, 3 de 19 fechas de inscripción están mal:
- un año 2006 en lugar de 2026;
- una fecha igual a la de nacimiento;
- un texto `30/11/20026`.

**Decisión (RN-46):** una fecha de inscripción fuera del periodo de captación se importa vacía, con la advertencia "fecha dudosa" y el texto original guardado. La administradora la corrige en la revisión. Lo mismo vale para fechas de nacimiento imposibles (menos de 12 o más de 80 años).

### H9 · Un tercio de los inscritos de ejemplo son menores

Según su fecha de nacimiento, 6 de los 19 inscritos de Ivirgarzama tenían 17 años al momento del análisis. Esto confirma la regla RN-35 (registrar al padre, madre o tutor) y la importancia de capturar la edad en la conversación.

### H10 · Datos nuevos que valen para los reportes

| Dato | Viene en | Para qué sirve |
|---|---|---|
| Colegio de procedencia | Inscritos (y el nombre de hoja del archivo del colegio) | Saber qué colegios aportan inscritos; planificar visitas |
| Cómo conoció la universidad | Inscritos (2 de 19 lo tienen) | Atribución declarada, complementa la atribución por anuncio |
| Tipo de beca | Inscritos | Medir el efecto de campañas como la beca anticipada |
| Modalidad (presencial, virtual) | Preuniversitario | Interés por modalidad |
| Correo electrónico | Preuniversitario | Contacto alternativo |

**Decisión:**
- Nuevo catálogo `unidad_educativa` (colegios, con localidad y departamento) y su enlace desde `contacto` e `inscrito`.
- Nuevo catálogo `medio_conocimiento` (Facebook, TikTok, Instagram, test vocacional, visita a colegio, recomendación, feria, otro).
- `lead` gana `modalidad` y `medio_conocimiento_id`.
- La vista `rpt_lead` suma colegio y medio de conocimiento.

### H11 · Las muestras no se cruzan entre sí

No hay ningún teléfono repetido entre los cinco archivos. Es normal en muestras pequeñas, pero significa que **la demo necesita datos de ejemplo armados a propósito**: el mismo prospecto en dos campañas y en el informe de inscritos, para mostrar la unificación y el cruce. Esto queda en la tarea T-26 del backlog.

---

## 3. Cómo se importa cada archivo

| Columna de origen | Campo del sistema | Tratamiento |
|---|---|---|
| **Campaña beca anticipada** | | Etiqueta de origen: "Base: Beca anticipada nov 2026"; país por defecto: Bolivia |
| Contacto | `contacto_identidad.nombre_perfil` | Nombre de perfil, no confirmado; los números largos se descartan como nombre |
| Teléfono / WhatsApp | `contacto.telefono_e164` | RN-30 |
| Línea / Cuenta Entrada | `linea` → sede | Alias de línea |
| Fecha + Observación | — | Historial: queda en el archivo (RN-47) |
| **Reporte de chats** | | La columna de teléfono es sospechosa (H2) |
| ID Conversación, enlace | Fila original | Solo auditoría |
| Teléfono / WhatsApp | — | `no es teléfono` o `probable`: no crea contactos |
| Línea, Observaciones, Fecha | — | Historial: queda en el archivo |
| **Cursos preuniversitarios** | | Etiqueta de origen: "Base: Curso preuniversitario"; país por defecto: Bolivia |
| Nombres + Apellidos | `contacto.nombre` | Unión de dos columnas |
| Teléfono | `contacto.telefono_e164` | RN-30 (tres países) |
| Campus | `lead.sede_id` | Alias de sede |
| Carrera | `lead.carrera_id` | Alias de carrera |
| Email | `contacto.email` | — |
| Modalidad | `lead.modalidad` | — |
| Llamada | `contacto.sin_whatsapp` | Solo si indica número equivocado o sin WhatsApp; el resto es historial y queda en el archivo |
| Nota | — | Historial. Las inscripciones se confirman solo con el cruce de inscritos |
| Estado, Código Moodle, Código | Fila original | Propios del curso, no del CRM |
| **Unidad educativa** | | Colegio: tomado del nombre de la hoja; etiqueta de origen: "Base: Colegio España"; país por defecto: **Brasil** |
| Nombre Completo | `contacto.nombre` | Sin espacios sobrantes |
| Celular | `contacto.telefono_e164` | RN-30 con Brasil por defecto |
| Carrera definida | `lead.carrera_id` | Alias; "Otros" → vacío |
| Interés, Segundo mensaje, Tercer Mensaje y sus fechas | `contacto.sin_whatsapp` | "No tiene WhatsApp" / "No cuenta con WhatsApp" marca el contacto; el resto es historial y queda en el archivo |
| **Inscritos, Ivirgarzama** | | Encabezado en la fila 7, columna B; sede y responsable del título |
| Fecha Inscripción | `inscrito.fecha_inscripcion` | RN-46 (fechas dudosas) |
| Nombre completo | `inscrito.nombre_completo` | — |
| Celular | `inscrito.telefono_e164` | RN-30 |
| Colegio / LUGAR | `unidad_educativa`, `localidad` | Se separa por el guion: colegio a la izquierda, localidad a la derecha (19 de 19 casos) |
| Como ha conocido la Universidad | `inscrito.medio_conocimiento` | Alias |
| Tipo de Beca | `inscrito.tipo_beca` | — |
| Carerra | `inscrito.carrera_id` | Alias |
| FECHA DE NACIMIENTO | `inscrito.fecha_nacimiento` | Pasa al contacto si coincide (RN-41) |

---

## 3b. Antes de usar las bases en campañas

Los contactos de los Excel no traen consentimiento registrado para recibir promociones. Para escribirles primero por WhatsApp hacen falta plantillas aprobadas por Meta y que la persona haya aceptado recibir mensajes de la universidad (RN-34). Un envío masivo sin ese consentimiento es justo lo que provocó el bloqueo de una línea. Antes de la primera campaña con estas bases hay que definir cómo se obtendrá el consentimiento (por ejemplo, un primer contacto por un canal que lo permita, o anuncios que inviten a escribir).

## 4. Plantilla maestra

[`plantilla-maestra.xlsx`](plantilla-maestra.xlsx) tiene una hoja de instrucciones (**Léeme**) y tres hojas de trabajo:

1. **Consultas y gestiones:** una fila por gestión, con columnas fijas y listas desplegables para sede, carrera, línea, tipo y resultado. Sirve para cualquier campaña mientras se siga trabajando en Excel.
2. **Inscritos:** formato de referencia, por si más adelante Plataforma acepta un formato común. Hoy no se les pide: el CRM importa su informe tal como llega. Incluye CI, sexo, una sede por fila y los datos del tutor, y calcula la edad al inscribirse y marca a los menores de 18.
3. **Listas:** los valores permitidos (provisionales hasta tener los catálogos oficiales).

La plantilla no reemplaza al importador flexible: los archivos antiguos se seguirán importando como vengan. Lo que hace es que los nuevos lleguen sin ambigüedades. **Todas estas propuestas se presentan después de la demo.**

**Recomendaciones por área:**

| Área | Recomendación |
|---|---|
| Operadores | Usar la plantilla para toda campaña nueva hasta que el CRM esté en piloto; nunca escribir el resultado final en una nota libre |
| Administradoras | Fijar una lista única de carreras y sedes (la hoja "Listas") y validarla |
| Plataforma | No se les pide cambios: el CRM se adapta a su formato. Una administradora solicitará que incluyan el CI |

---

## 5. Cambios en otros documentos

| Documento | Versión | Cambio |
|---|---|---|
| 01 · Especificación funcional | 0.5 | RN-30, RN-31, RN-40, RN-41 y RN-42 ampliadas; nuevas RN-43 a RN-47; nueva HU-40 (registrar una gestión); HU-29 y HU-30 actualizadas |
| 02 · Modelo de datos y esquema | 0.5 / v1.4 | Nuevas tablas `gestion`, `alias_catalogo`, `unidad_educativa`, `medio_conocimiento`; `inscrito` sin CI obligatorio y con campos nuevos; bases de contactos con etiqueta de origen; `contacto.sin_whatsapp` |
| 05 · Backlog | 0.3 | Más horas en normalización y cruce; nueva tarea de alias; importación sin historiales; plan recalculado |

---

## 6. Código de referencia

- [`normalizacion.py`](normalizacion.py): la función de teléfonos (RN-30 v2), la regla de columna sospechosa y la normalización de textos. Es la base de la tarea T-09.
- [`test_normalizacion.py`](test_normalizacion.py): pruebas con los casos reales de estos Excel (5 pruebas, todas pasan).

---

## Historial de cambios

| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 2026-12-03 | Primer análisis de los 5 Excel de ejemplo. |
| 0.2 | 2026-12-03 | Empezar limpio: de los Excel solo se importa la persona y su interés, con etiqueta de origen; las gestiones no se importan. Plataforma: no se les pide cambios, el CI lo solicitará una administradora. Campus Florida confirmado. Propuestas para después de la demo. Aviso de consentimiento antes de usar las bases en campañas. |
