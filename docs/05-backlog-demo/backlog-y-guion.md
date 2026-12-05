# 05 · Backlog de la demo y guion

**CRM de Marketing y Telemarketing** · Versión 0.4 (borrador) · 4 de diciembre de 2026

La demo del **miércoles 16 de diciembre** sigue entrando, pero sin margen: quedan **67,5 horas imprescindibles** para unas **68,6 horas** disponibles del 4 al 15 de diciembre. T-01 y T-02 están hechas; T-03 pasó del 3 al 4. Las parejas por sede (RN-80, RN-81), las respuestas desde la app (RN-19) y el informe diario en el formato de la unidad (HU-44) sumaron 4 horas. Para compensar se aplicaron de antemano dos recortes de la lista de la sección 4 (artículos sin versiones y cruce sin candidatos por nombre parecido), y el congelamiento de funciones pasa al lunes 14. Las tareas deseables (16,5 h) y la IA (5 h) entran solo si el plan va adelantado.

El backlog completo también está en [`backlog-demo.csv`](backlog-demo.csv), para importarlo a GitHub Projects, Trello, Jira o una hoja de cálculo. Las historias (`HU-xx`) y reglas (`RN-xx`) están en la [especificación funcional](../01-especificacion-funcional/especificacion-funcional.md); las pantallas (`Pxx`), en el [documento 04](../04-experiencia/experiencia-y-pantallas.md).

---

## 1. Capacidad y supuestos

| Concepto | Valor |
|---|---|
| Periodo de construcción | 3 al 15 de diciembre de 2026 (13 días); quedan 12, del 4 al 15 |
| Dedicación | 40 horas por semana, unas 5,7 horas por día en promedio |
| Capacidad estimada | 74 horas en total; 68,6 horas del 4 al 15 |
| Hecho | 4 horas (T-01 y T-02) |
| Imprescindible pendiente | 67,5 horas (98% de lo que queda) |
| Colchón | 1 hora, más los días 13 a 15 con menos carga |
| Deseable | 16,5 horas, solo con el plan adelantado |
| Opcional (IA) | 5 horas, solo con el plan adelantado y las deseables hechas |

**Supuestos:** las estimaciones son para la versión de demo de cada función (columna "Alcance en la demo"), no para la versión del piloto. La normalización de teléfonos parte del código de referencia y las pruebas del documento 06. Las versiones exactas de las imágenes de Docker y las librerías se fijan en T-02.

---

## 2. Backlog

Ordenado por prioridad. Dentro de cada grupo, en el orden en que conviene construir.

| ID | Épica | Tarea | Alcance en la demo | Historias y reglas | Horas | Depende de |
|---|---|---|---|---|---|---|
| | **Imprescindible** | | | | **71,5** | |
| T-01 ✅ | Fundaciones | Repositorio Git y estructura | Monorepo backend/, frontend/, infra/, docs/; README y convenciones de commits | — | 1 | — |
| T-02 ✅ | Fundaciones | docker-compose de desarrollo | PostgreSQL 16 con pgvector, backend, frontend, n8n y Metabase; archivo .env de ejemplo | RNF-11 | 3 | T-01 |
| T-03 ✅ | Fundaciones | Migración inicial | Alembic con esquema_v1.sql y datos iniciales; comando para recrear la base | — | 2 | T-02 |
| T-04 ✅ | Fundaciones | Base del backend | FastAPI: configuración, sesión de base de datos, /salud, logs estructurados, pytest | RNF-12 | 3 | T-03 |
| T-05 ✅ | Fundaciones | Inicio de sesión y roles | Login, sesión con expiración, Argon2, permisos por rol; usuarios de prueba por script | HU-34, RNF-05 | 2 | T-04 |
| T-08 ✅ | Fundaciones | Catálogos provisionales | Las 8 sedes, carreras, oferta y periodo 1/2027 con datos provisionales; parejas por sede por script | HU-37, HU-41 | 1,5 | T-03 |
| T-06 ✅ | Fundaciones | Base del frontend | React + TypeScript + Vite, rutas, barra superior, variables CSS desde rumbo-tokens.json, pantalla de login | P01 | 3 | T-05 |
| T-07 | Fundaciones | Conexión con Meta | App de Meta, número de prueba de la Cloud API, verificación del webhook, túnel rápido de Cloudflare | HU-36 | 2 | T-04 |
| T-09 ✅ | Datos | Normalización de teléfonos | RN-30 v2: país por defecto, Bolivia, Brasil, Perú y vecinos, estados y regla de columna; partir de normalizacion.py y sus pruebas (documento 06) | RN-30 | 2 | T-04 |
| T-12 ✅ | WhatsApp | Recepción de mensajes | Webhook con verificación de firma; contacto e identidad; conversación abierta única; mensajes sin duplicados; copias de lo enviado desde la app (coexistencia) sin importar el historial | RN-12, RN-17, RN-19, RNF-01 | 5 | T-07, T-09 |
| T-13 | WhatsApp | Envío de mensajes | Texto e imagen, estados de entrega, bloqueo fuera de la ventana de 24 h | HU-02, HU-10, RN-16 | 2,5 | T-12 |
| T-15 | Asignación | Motor de asignación | Equipo de la sede primero, rotación con tope, cola por sede, continuidad y desborde con parámetro; prueba de dos asignaciones simultáneas | RN-01 a RN-04, RN-07, RN-80, RN-81 | 6 | T-12 |
| T-16 | Asignación | Temporizadores | Reasignación por primera respuesta vencida y cierre a las 72 h; tarea cada minuto | RN-05, RN-15 | 2 | T-15 |
| T-17 | Bandeja | Tiempo real | WebSocket para mensajes nuevos y asignaciones | HU-04, RNF-03 | 2 | T-12 |
| T-18 | Bandeja | Bandeja: lista y chat | Lista con pestañas, chat y compositor, según el wireframe P02 | HU-01 a HU-04 | 4 | T-06, T-13, T-15, T-17 |
| T-33 | Bandeja | Bandeja: acciones | Tomar, Transferir y Cerrar con motivo; botones deshabilitados con su explicación | HU-05 a HU-08 | 4 | T-18, T-16 |
| T-19 | Bandeja | Estado del operador | Selector disponible, pausa, desconectado y señal de sesión; sin detección automática de desconexión | HU-05 | 1 | T-18 |
| T-20 | Leads | Ficha y etapas del lead | Ficha mínima junto al chat, tutor para menores, marca de intención de inscribirse, etapas automáticas, perdido con motivo | HU-15, HU-16, RN-20, RN-21, RN-35 | 4 | T-33 |
| T-22 | Derivaciones | Derivar a Plataforma | Datos mínimos por tipo, texto listo para copiar, el lead pasa a derivado | HU-27, RN-51 | 1,5 | T-20 |
| T-21 | Repositorio | Artículos y atajos | Crear, editar y publicar con vigencia, sin versiones (recorte 3 aplicado); insertar con / en el compositor; el lead pasa a informado | HU-20, HU-21, RN-60 a RN-63 | 2,5 | T-18 |
| T-10 | Datos | Importar bases de contactos | Detección de encabezados, datos a nivel de archivo, unión de columnas, nombre de perfil, etiqueta de origen y marca sin WhatsApp; sin historiales (RN-47); vista previa y errores | HU-29, RN-40, RN-44, RN-47 | 4 | T-09, T-34 |
| T-11 | Datos | Importar inscritos y cruzar | Sin CI obligatorio; cruce por CI, teléfono y nombre + fecha de nacimiento, y lista de sin coincidencia (recorte 4 aplicado); colegio y localidad; fechas dudosas | HU-30, RN-41, RN-42, RN-46 | 3,5 | T-10, T-20 |
| T-23 | Reportes | Tableros en Metabase | Rol de solo lectura; informe diario de telemarketing en el formato de la unidad (vista rpt_jornada ya probada), consolidado e indicadores con descarga en Excel; tablero de embudo y perfil | HU-32, HU-44, RN-82, RN-90 | 3,5 | T-11 |
| T-25 | Administración | Parámetros y usuarios | Cambio de parámetros (incluido el desborde) y alta de usuarios por script; sin pantalla | HU-34, HU-35 | 1 | T-05 |
| T-26 | Demo | Datos de ejemplo | A partir de los 5 Excel reales: agregar a propósito personas repetidas entre bases y con el informe de inscritos (las muestras no se cruzan entre sí) | — | 1 | T-10, T-11 |
| T-27 | Demo | Entorno de la demo | Correr en tu laptop con túnel con nombre y URL fija; respaldo de la base antes de la demo | — | 1 | T-07 |
| T-28 | Demo | Guion y ensayo | Ensayo completo dos veces, video de respaldo grabado | — | 2 | T-26, T-27 |
| T-34 | Datos | Alias de catálogos | Tabla de alias, búsqueda exacta, alias y parecido (pg_trgm); confirmación en la vista previa de la importación | RN-43 | 1,5 | T-03, T-09 |
| | **Deseable** | | | | **16,5** | |
| T-14 | WhatsApp | Agrupar ráfagas | Lote por 20 s de silencio; un solo aviso por ráfaga | RN-10, RN-11 | 2 | T-12 |
| T-24 | Supervisión | Pantalla propia del tablero en vivo | Según el wireframe P06; en la demo lo reemplaza el tablero de operación de Metabase | HU-12, HU-13 | 4 | T-15, T-17 |
| T-30 | Administración | Pantalla de parámetros | Editar parámetros y horario desde la interfaz | HU-35 | 2 | T-25 |
| T-31 | Demo | Despliegue en Oracle Cloud | Servidor encendido 24 h para que las administradoras lo prueben solas | — | 2 | T-27 |
| T-32 | Datos | Candidatos por nombre parecido | Candidatos del cruce por nombre parecido y pantalla lado a lado del wireframe P09 con resaltado de coincidencias | HU-31 | 3 | T-11 |
| T-35 | Gestiones | Registrar una gestión desde la ficha | Tipo, propósito, resultado, nota y fecha de próximo contacto; historial en la ficha desde el primer día de uso | HU-40, RN-45, RN-83 | 2 | T-20 |
| T-36 | Reportes | Cierre de jornada | Pantalla P14: informe del día ya calculado y tres campos (comentarios, otros recibidos, observaciones) | HU-45, RN-84 | 1,5 | T-23 |
| | **Opcional** | | | | **5** | |
| T-29 | IA | Extracción de la ficha con IA | Analizar con Gemini (capa gratuita, solo datos de prueba), ficha con valores sugeridos | HU-24 | 5 | T-20 |

---

## 3. Plan por día

| Día | Tareas | Horas |
|---|---|---|
| jue 3 dic | T-01 Repositorio Git y estructura, T-02 docker-compose de desarrollo | 4 |
| vie 4 dic | T-03 Migración inicial, T-04 Base del backend, T-08 Catálogos provisionales | 6,5 |
| sáb 5 dic | T-05 Inicio de sesión y roles, T-06 Base del frontend, T-07 Conexión con Meta | 7 |
| dom 6 dic | T-09 Normalización de teléfonos, T-12 Recepción de mensajes | 7 |
| lun 7 dic | T-13 Envío de mensajes, T-17 Tiempo real, T-25 Parámetros y usuarios | 5,5 |
| mar 8 dic | T-15 Motor de asignación | 6 |
| mié 9 dic | T-16 Temporizadores, T-18 Bandeja: lista y chat | 6 |
| jue 10 dic | T-19 Estado del operador, T-33 Bandeja: acciones, T-34 Alias de catálogos | 6,5 |
| vie 11 dic | T-20 Ficha y etapas del lead, T-22 Derivar a Plataforma | 5,5 |
| sáb 12 dic | T-10 Importar bases de contactos, T-21 Artículos y atajos | 6,5 |
| dom 13 dic | T-11 Importar inscritos y cruzar, T-26 Datos de ejemplo | 4,5 |
| lun 14 dic | T-23 Tableros en Metabase, T-27 Entorno de la demo | 4,5 |
| mar 15 dic | T-28 Guion y ensayo | 2 |

### Hitos de control

| Fecha | Hito | Si no se cumple |
|---|---|---|
| Domingo 6 | Un mensaje enviado al número de prueba aparece en la base y se responde desde el backend | Es el riesgo técnico principal (Meta y túnel): se resuelve antes de seguir, aunque se atrase lo demás |
| Jueves 10 | La bandeja funciona de punta a punta: llega un mensaje, se asigna a la pareja de su sede, se responde, se cierra | Se aplica el orden de recorte (sección 4) |
| Lunes 14 | **Congelamiento de funciones:** todo lo imprescindible integrado | Desde aquí solo se corrigen errores |
| Martes 15 | Dos ensayos completos sin fallas y video de respaldo grabado | Se presenta con el video y se muestra en vivo solo lo estable |

---

## 4. Orden de recorte

Si un hito se atrasa, se recorta en este orden, de lo que menos afecta la demo a lo que más:

Ya aplicados el 4 de diciembre: T-21 sin versiones de artículos y T-11 sin candidatos por nombre parecido (pasan a T-32, deseable).

1. Todas las tareas deseables y la IA.
2. T-34 sin búsqueda por parecido: los alias de carreras y sedes de los Excel de ejemplo se cargan por script.
3. T-23 solo con el informe diario y el consolidado; el tablero de embudo y perfil pasa a la etapa de iteración.
4. T-17 sin WebSocket: la bandeja consulta cada 3 segundos.
5. T-11 con el informe de inscritos cargado por script en lugar del asistente de importación.

No se recortan, porque son el corazón de lo que se quiere demostrar: la recepción de mensajes, la asignación por sede con tope, la bandeja, el cruce con inscritos y el informe diario.

---

## 5. Definición de terminado

Una tarea está terminada cuando:

- Cumple los criterios de aceptación de sus historias, **en el alcance de la demo** indicado.
- Las reglas de negocio que implementa tienen pruebas automatizadas (pytest), en especial RN-01 a RN-05, RN-12, RN-17, RN-30, RN-41, RN-43, RN-80 y RN-81, y las pruebas del esquema (`docs/02-modelo-de-datos/pruebas/`) siguen pasando.
- Corre con `docker compose up` desde un repositorio limpio.
- Los textos de la interfaz siguen la guía de voz del sistema de diseño Rumbo.
- Está integrada en `main` con un pull request y squash merge, con un mensaje que nombra la tarea (ver `CONTRIBUTING.md`).

---

## 6. Guion de la demo (unos 20 minutos)

**Público:** las dos administradoras de marketing. **Objetivo:** que vean resueltos, con sus propios ejemplos, los problemas que hoy tienen, y que den el visto bueno para pasar a la etapa de iteración.

**Montaje:** dos navegadores con dos operadores conectados (por ejemplo, Paolo y una administradora como segunda operadora) y dos celulares que escriben al número de prueba como si fueran prospectos. En la demo, el parámetro de primera respuesta se baja a 1 minuto, para mostrar la reasignación sin esperar 10.

| # | Momento | Qué se muestra | Problema de hoy que resuelve | Min |
|---|---|---|---|---|
| 1 | Contexto | Los cinco problemas del diagnóstico, en una frase cada uno | — | 1 |
| 2 | Una sola base, en limpio | Se importan dos de los Excel reales, cada uno con su formato (el del colegio con celulares de Brasil). El sistema reconoce los encabezados, aprende cómo se escribe cada carrera y muestra cuántos contactos únicos quedaron, cuáles no tienen WhatsApp y qué teléfonos no sirven. Los historiales se quedan en los archivos | Excel duplicados y sin formato común | 3 |
| 3 | Reparto por sede, sin choques | Los dos celulares escriben a la línea de una sede: las conversaciones van a la pareja de esa sede. Un operador de otra sede intenta "Tomar" un chat ajeno y la interfaz le explica por qué no puede. Una administradora activa el desborde y, con la pareja ocupada, el siguiente mensaje pasa a otro operador | Varios operadores atienden el mismo chat; sedes sin responsable | 3 |
| 4 | Respuesta con el repositorio | El operador escribe `/medicina-gyr` y envía la ficha oficial con su imagen; el lead pasa a "Informado". Se completa la ficha y, si es menor, se registra al tutor | Cada operador responde con sus propias notas | 3 |
| 5 | Nada queda olvidado | Una conversación se deja sin responder: al minuto vuelve sola a la cola y se reasigna | Chats que nadie atiende | 2 |
| 6 | Derivación | Se deriva a Plataforma; el sistema arma el mensaje con los datos completos | Derivaciones sin seguimiento | 2 |
| 7 | Cruce con inscritos | Se importa el Excel de inscritos: los leads pasan a "Inscrito" solos y se ven los casos dudosos | El cruce manual contra los Excel de Plataforma | 3 |
| 8 | Reportes | El informe diario de la jornada de la demo, ya calculado en el formato de la unidad (por funcionario y por sede), su consolidado y la descarga en Excel. Después, embudo por sede y carrera y perfil por sexo y edad, filtrando en vivo | Horas llenando y consolidando planillas a mano | 3 |
| 9 | Próximos pasos | IA como copiloto, cierre de jornada (HU-45), comentarios de las páginas (HU-43), piloto en marzo y qué se necesita: verificación del negocio en Meta, conexión de los números en coexistencia y autorización formal de datos | — | 1 |

### Preparación (lunes 14 y martes 15)

- [ ] Registrar los dos celulares como destinatarios del número de prueba de Meta.
- [ ] Cargar los datos de ejemplo y respaldar la base para restaurarla entre ensayos.
- [ ] Bajar `asignacion.primera_respuesta_min` a 1 (y devolverlo a 10 después).
- [ ] Publicar al menos tres artículos con atajo: una ficha de carrera, una promoción vigente y una sede.
- [ ] Preparar el Excel de inscritos de ejemplo (con el formato real de Plataforma) con un caso por teléfono, uno por nombre y fecha de nacimiento, y uno dudoso.
- [ ] Cargar las parejas por sede y dejar el desborde apagado (se activa en vivo en el momento 3).
- [ ] Dejar abiertos el informe diario del día y el tablero de embudo y perfil con los filtros de la historia.
- [ ] Verificar el túnel con URL fija y que el webhook de Meta apunte a ella.
- [ ] Grabar el video de respaldo del recorrido completo.

### Plan B

Si falla internet o Meta durante la demo, se muestra el video de respaldo para los pasos 3 a 6 y se sigue en vivo con los pasos 2, 7 y 8, que no dependen de WhatsApp.

---

## 7. Riesgos de la construcción

| Riesgo | Señal temprana | Respuesta |
|---|---|---|
| La configuración de Meta (app, número de prueba, webhook) lleva más de lo previsto | El domingo 6 todavía no llega un mensaje | Es la prioridad hasta resolverla; se usa el túnel rápido aunque cambie de URL |
| La bandeja (T-18 y T-33) se extiende | El miércoles 9 sin recorrido completo | Orden de recorte; la bandeja no se recorta |
| La importación flexible (T-10, T-34) lleva más de lo previsto | El viernes 11 sin poder importar el Excel del colegio | Recorte 2: alias por script; plantilla de columnas fija para la demo y el resto en la etapa de iteración |
| Cansancio por trabajar después del turno | Días con menos de 4 horas efectivas | El colchón del lunes 14 absorbe hasta dos días flojos; si se agota, se recorta |
| Problemas con pgvector o la IA | — | La IA es opcional: no afecta la demo |

---

## Historial de cambios

| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 2026-12-02 | Primer borrador: 33 tareas estimadas, plan por día, hitos, recorte y guion de la demo. |
| 0.2 | 2026-12-03 | Ajuste por los Excel reales (documento 06): T-09, T-10 y T-11 suben de horas; nuevas T-34 (alias) y T-35 (registrar gestión, deseable); T-26 usa los Excel reales; plan por día recalculado; colchón de 4 horas. |
| 0.3 | 2026-12-03 | Empezar limpio (RN-47): T-10 importa solo personas e intereses, con etiqueta de origen, sin historiales (5 → 4 h). |
| 0.4 | 2026-12-04 | T-01 y T-02 hechas; T-03 pasa al 4. Parejas por sede y desborde (T-15 +2 h, T-08 +0,5 h), respuestas desde la app (T-12 +1 h), informe diario en el formato de la unidad (T-23 +0,5 h, con la vista ya probada). Recortes 3 y 4 aplicados de antemano (T-21 −0,5 h, T-11 −1 h; candidatos por nombre parecido a T-32). Nueva T-36 (cierre de jornada, deseable). Plan por día recalculado; congelamiento el lunes 14; guion con reparto por sede e informe diario. |
