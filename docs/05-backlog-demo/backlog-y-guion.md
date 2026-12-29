# 05 · Backlog de la demo y guion

**CRM de Marketing y Telemarketing** · Versión 0.6 (propuesta) · 23 de diciembre de 2026

La demostración institucional es el **sábado 26 de diciembre de 2026**. El congelamiento propuesto es el **miércoles 23**, al cierre de la jornada en Bolivia. El plan concentra la construcción, la aceptación y la grabación del respaldo entre el 18 y el 23. El 24 y el 25 quedan disponibles para una comprobación breve si hace falta.

El backlog completo también está en [`backlog-demo.csv`](backlog-demo.csv), para importarlo a GitHub Projects, Trello, Jira o una hoja de cálculo. Las historias (`HU-xx`) y reglas (`RN-xx`) están en la [especificación funcional](../01-especificacion-funcional/especificacion-funcional.md); las pantallas (`Pxx`), en el [documento 04](../04-experiencia/experiencia-y-pantallas.md).

---

## 1. Capacidad y supuestos

| Concepto | Valor |
|---|---|
| En `main` tras T-17 | 15 tareas (T-01 a T-09, T-12, T-13, T-15 a T-17 y T-25). Las primeras nueve sumaban 19,5 h en la estimación histórica |
| T-12 | Integrada por el PR #18 y con prueba real aprobada. El plan reservó 2 h para su cierre. La implementación probada correspondía a 5 h en la estimación anterior |
| Frente A, comunicaciones y atención | 11 tareas, 35,5 h |
| Frente B, datos y reportes | 5 tareas, 16 h |
| Preparación y ensayos | T-27 y T-28, 5 h |
| Pendiente al iniciar el plan | 19 tareas, 58,5 h-persona |
| Pendiente tras T-17 | 13 tareas, 39,5 h-persona |
| Corte del 23 de diciembre | 18 tareas integradas, 51 h del presupuesto inicial |
| Pendiente tras integrar T-20 | **8 tareas, 19 h-persona** |
| Capacidad de una persona | Aproximadamente 34–36 h entre el 18 y el 23, contando el fin de semana. Al iniciar el plan, la brecha era de 22,5–24,5 h |
| Capacidad propuesta | Dos personas técnicas con unas 6 h efectivas por día durante seis días (72 h-persona), con 13,5 h de margen total. Disponibilidad del fin de semana por confirmar |
| Tiempo de Paolo y participantes | Paolo reserva 2–3 h para aprobación, Meta y T-27/T-28 dentro de la capacidad técnica si cubre uno de los frentes. Reservar también 1–2 h para una segunda persona operadora en los ensayos y confirmar el dispositivo autorizado |
| Fuera del calendario | 7 deseables (16,5 h) y la tarea de IA (5 h) |

Las estimaciones incluyen implementación, pruebas y revisión para el alcance de la demo. El calendario y la capacidad de la tabla se formularon el 18 de diciembre. El saldo al corte mide el esfuerzo presupuestado, y la capacidad disponible al cierre del 23 debe confirmarse con Paolo antes de decidir el candidato y el alcance del ensayo. El [relevo de ingeniería](handover.md) registra la próxima asignación y el estado de los dos frentes.

---

## 2. Backlog

Las marcas indican integración en `main`. Las horas de las filas integradas conservan su estimación histórica. Las filas pendientes muestran el esfuerzo presupuestado al inicio del plan. La evidencia de T-12 está en [la nota de integración](../guias/aceptacion-t12-docker.md) y la [verificación real de Meta](../guias/validacion-t12-meta.md).

| ID | Épica | Tarea | Alcance en la demo | Historias y reglas | Horas | Depende de |
|---|---|---|---|---|---|---|
| | **Imprescindible** | | | | **78** | |
| T-01 ✅ | Fundaciones | Repositorio Git y estructura | Monorepo backend/, frontend/, infra/, docs/; README y convenciones de commits | — | 1 | — |
| T-02 ✅ | Fundaciones | docker-compose de desarrollo | PostgreSQL 16 con pgvector, backend, frontend, n8n y Metabase; archivo .env de ejemplo | RNF-11 | 3 | T-01 |
| T-03 ✅ | Fundaciones | Migración inicial | Alembic con esquema_v1.sql y datos iniciales; comando para recrear la base | — | 2 | T-02 |
| T-04 ✅ | Fundaciones | Base del backend | FastAPI: configuración, sesión de base de datos, /salud, logs estructurados, pytest | RNF-12 | 3 | T-03 |
| T-05 ✅ | Fundaciones | Inicio de sesión y roles | Login, sesión con expiración, Argon2, permisos por rol; usuarios de prueba por script | HU-34, RNF-05 | 2 | T-04 |
| T-08 ✅ | Fundaciones | Catálogos provisionales | Las 8 sedes, carreras, oferta y periodo 1/2027 con datos provisionales; parejas por sede por script | HU-37, HU-41 | 1,5 | T-03 |
| T-06 ✅ | Fundaciones | Base del frontend | React + TypeScript + Vite, rutas, barra superior, variables CSS desde rumbo-tokens.json, pantalla de login | P01 | 3 | T-05 |
| T-07 ✅ | Fundaciones | Conexión con Meta | App de Meta, número de prueba de la Cloud API, verificación del webhook, túnel rápido de Cloudflare | HU-36 | 2 | T-04 |
| T-09 ✅ | Datos | Normalización de teléfonos | RN-30 v2: país por defecto, Bolivia, Brasil, Perú y vecinos, estados y regla de columna; partir de normalizacion.py y sus pruebas (documento 06) | RN-30 | 2 | T-04 |
| T-12 ✅ | WhatsApp | Recepción de mensajes | Recepción, deduplicación y coexistencia; persistencia comprobada con un mensaje real de prueba | RN-12, RN-17, RN-19, RNF-01 | 2 | T-07, T-09 |
| T-25 ✅ | Administración | Parámetros y usuarios | Cambio de parámetros de asignación y cierre con bitácora, incluido el desborde; alta de usuarios de prueba por script | HU-34, HU-35, RN-81, RN-91 | 1,5 | T-05 |
| T-34 ✅ | Datos | Alias de catálogos | Tabla de alias, búsqueda exacta, alias y parecido (pg_trgm); confirmación en la vista previa de la importación | RN-43 | 2 | T-03, T-09 |
| T-13 ✅ | WhatsApp | Envío de mensajes | Responder con texto e imagen desde conversaciones asignadas, actualizar entrega por webhook y bloquear envíos fuera de la ventana de 24 h | HU-02, HU-10, RN-16 | 4 | T-12 |
| T-15 ✅ | Asignación | Motor de asignación | Equipo de sede, rotación con tope, continuidad, desborde configurable y reparto de cola al liberar cupo. Contrato de disponibilidad para T-19 y pruebas simultáneas en PostgreSQL | RN-01 a RN-04, RN-07, RN-09, RN-80, RN-81 | 7 | T-08, T-12, T-25 |
| T-16 ✅ | Asignación | Temporizadores | Plazo hábil, reasignación sin el operador anterior, reparto al abrir el horario y cierre tras 72 h por defecto. Ejecución cada minuto | RN-05, RN-09, RN-15 | 2,5 | T-15 |
| T-17 ✅ | Bandeja | Tiempo real | WebSocket con avisos privados tras guardar mensajes, asignar, reasignar y cerrar. Bandeja en vivo con reconexión | HU-04, RNF-03 | 2 | T-12, T-15 |
| T-10 ✅ | Datos | Importar bases de contactos | Detección de encabezados, datos a nivel de archivo, unión de columnas, nombre de perfil, etiqueta de origen y marca sin WhatsApp; sin historiales (RN-47); vista previa y errores | HU-29, RN-40, RN-44, RN-47 | 5 | T-09, T-34 |
| T-18 ✅ | Bandeja | Bandeja: lista y chat | Lista con pestañas, chat y compositor, según el wireframe P02 | HU-01 a HU-04 | 5,5 | T-06, T-13, T-15, T-17 |
| T-33 ✅ | Bandeja | Bandeja: acciones | Tomar, Transferir y Cerrar con motivo; botones deshabilitados con su explicación | HU-05 a HU-08 | 4 | T-18, T-16 |
| T-19 | Bandeja | Estado del operador | Selector disponible, pausa, desconectado y señal de sesión; sin detección automática de desconexión | HU-05 | 1 | T-18 |
| T-20 ✅ | Leads | Ficha y etapas del lead | Ficha mínima junto al chat, tutor para menores, marca de intención de inscribirse, etapas automáticas, perdido con motivo | HU-15, HU-16, RN-20, RN-21, RN-35 | 4 | T-33 |
| T-21 | Repositorio | Artículos y atajos | Crear, editar y publicar con vigencia, sin versiones (recorte 3 aplicado); insertar con / en el compositor; el lead pasa a informado | HU-20, HU-21, RN-60 a RN-63 | 2,5 | T-18, T-20 |
| T-22 | Derivaciones | Derivar a Plataforma | Datos mínimos por tipo, texto listo para copiar, el lead pasa a derivado | HU-27, RN-51 | 1,5 | T-20 |
| T-11 | Datos | Importar inscritos y cruzar | Sin CI obligatorio; cruce por CI, teléfono y nombre + fecha de nacimiento, y lista de sin coincidencia (recorte 4 aplicado); colegio y localidad; fechas dudosas | HU-30, RN-41, RN-42, RN-46 | 4 | T-10, T-20 |
| T-27 | Demo | Entorno de la demo | Laptop con túnel con nombre y URL fija, configuración de prueba y respaldo verificable de la base | — | 2 | T-07 |
| T-23 | Reportes | Tableros en Metabase | Rol de solo lectura; informe diario de telemarketing en el formato de la unidad (vista rpt_jornada), consolidado e indicadores con descarga en Excel; tablero de embudo y perfil | HU-32, HU-44, RN-82, RN-90 | 3,5 | T-11 |
| T-26 | Demo | Datos de ejemplo | Excel ficticios con formatos representativos, personas repetidas entre bases y coincidencias con el archivo de inscritos | — | 1,5 | T-10, T-11 |
| T-28 | Demo | Guion y ensayo | Dos ensayos integrales del candidato, comprobación del plan B y video de respaldo | — | 3 | T-19, T-21, T-22, T-23, T-26, T-27 |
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
| vie 18 dic | T-12 Recepción de mensajes, T-25 Parámetros y usuarios, T-34 Alias de catálogos | 5,5 |
| sáb 19 dic | T-13 Envío de mensajes, T-15 Motor de asignación | 11 |
| dom 20 dic | T-16 Temporizadores, T-17 Tiempo real, T-10 Importar bases de contactos | 9,5 |
| lun 21 dic | T-18 Bandeja: lista y chat, T-33 Bandeja: acciones, T-19 Estado del operador | 10,5 |
| mar 22 dic | T-20 Ficha y etapas del lead, T-21 Artículos y atajos, T-22 Derivar a Plataforma, T-11 Importar inscritos y cruzar, T-27 Entorno de la demo | 14 |
| mié 23 dic | T-23 Tableros en Metabase, T-26 Datos de ejemplo, T-28 Guion y ensayo | 8 |

El calendario marca fechas objetivo de entrega. Los paquetes pueden empezar antes y las horas son la suma de su esfuerzo, por lo que una fila puede exceder la capacidad de un día. Para repartir el pico del 22, preparar T-27 entre el 18 y el 21 y adelantar las pruebas de cruce de T-11 con datos ficticios mientras termina T-20.

### Dependencias y trabajo en paralelo

- El camino crítico original era de 35 h y seguía T-12 → T-15 → T-17 → T-18 → T-33 → T-20 → T-11 → T-23 → T-28. Tras integrar T-20, el tramo pendiente va de T-11 a T-28 y suma 10,5 h presupuestadas. La espera de revisiones y de Meta puede alargarlo.
- **Frente A.** T-25 deja disponible el ajuste del desborde por consola para T-15. T-13 registra la primera respuesta y los cambios de estado. T-15 usa la transición a espera del prospecto para repartir el siguiente cupo. T-16 ejecuta los temporizadores cada minuto. T-17 refresca la bandeja con avisos tras confirmar los cambios. T-18 añade pestañas, filtros, ficha, historial y compositor sobre esa conexión. La [guía de validación en Docker](../guias/aceptacion-t18-docker.md) reproduce el chat en vivo, los ecos y la entrega. T-33 integra las [acciones de P02](../guias/aceptacion-t33-docker.md). T-19 usa el reparto de T-15 al pasar a disponible. T-20 habilita la etapa de T-21 y la derivación T-22. El atajo de T-21 puede prepararse sobre el compositor antes de conectar el cambio de etapa.
- **Frente B.** T-34 y T-10 están integradas. El PR #27 adelanta el lector y el cruce de T-11. El [contrato de etapas de T-20](../guias/aceptacion-t20-docker.md#contrato-para-el-cruce-de-inscritos) ya está disponible en `main`. Se pueden preparar las vistas y los permisos de Metabase para T-23 mientras llega T-11 y se verifican los eventos de atención. T-26 se cierra al comprobar los dos flujos de importación. El frente de datos trabaja en su propio worktree desde `main`.
- **Coordinación:** el frente A controla la bandeja, la recepción, el envío y la asignación. El frente B controla importaciones, alias, muestras y reportes. Mantener un responsable para el generador y el backlog. Revisar los PR en orden de dependencia. T-27 se reserva para el entorno de demo. T-28 necesita los dos frentes, los datos semilla y el entorno listo.

### Hitos de control

| Fecha | Hito | Si no se cumple |
|---|---|---|
| Vie 18 | T-12 integrada por el PR #18 y prueba con remitente autorizado aprobada | Hito cumplido |
| Lun 21 | Un mensaje llega a la bandeja, se asigna por sede, se responde y se cierra con motivo | Activar los recortes de alcance aprobados. Verificar la ruta mínima antes de ampliar el guion |
| Mar 22 | Cruce de inscritos y ficha coherentes, entorno de demo y respaldo listos | Ensayar con datos ficticios y decidir si el archivo de inscritos se carga por script |
| Mié 23 | **Congelamiento propuesto** después de las pruebas integrales, dos ensayos y la grabación del video disponible localmente | Congelar el candidato estable, corregir bloqueos puntuales y reducir el recorrido en vivo a pasos ensayados |
| Jue 24 y vie 25 | Ventana breve de comprobación del túnel, credenciales y video, si hace falta | Usar el candidato y el material preparados el 23 |
| Sáb 26 | Demostración institucional | Mostrar el respaldo o los pasos locales ensayados si falla Meta o internet |

---

## 4. Orden de recorte

Siguen vigentes los recortes del 4 de diciembre para T-21 (versiones de artículos) y T-11 (candidatos por nombre parecido en T-32). Las tareas deseables y la IA quedan fuera del calendario. Si un hito se atrasa, aplicar con Paolo el orden de recorte ya acordado:

1. T-34: catálogo exacto y alias cargados por script. Diferir la búsqueda por parecido (≈0,75 h de ahorro).
2. T-23: conservar informe diario, consolidado y descarga en Excel. Diferir los tableros de embudo y perfil (≈1 h).
3. T-17: actualizar la bandeja por consulta cada 3 segundos (≈1 h).
4. T-11: cargar el Excel de inscritos por script y conservar los mismos criterios de cruce y resultados (≈1,5 h).

Los cuatro recortes originales sumaban unas **4,25 h** de ahorro. T-34 y T-17 ya están integradas al corte del 23. Para ajustar lo que queda, Paolo decide el guion reducido según lo que pueda ensayarse. Se preservan los permisos, la ventana de 24 h, la deduplicación, el tope de asignación y los criterios de inscripción.

**Alcance mínimo:** importar contactos desde un Excel ficticio, verificar un mensaje entrante de prueba y responder desde la bandeja, demostrar asignación por sede y tope, completar la ficha mínima, cruzar inscritos y exportar el informe diario con su consolidado. El escenario de reserva conserva recepción simulada identificada como tal si todavía falta aceptación de Meta o falla el acceso en vivo. Los pasos extendidos se muestran solo después de ensayarlos.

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
| 2 | Una sola base, en limpio | Se importan Excel ficticios con formatos representativos, incluido un formato de colegio con teléfonos ficticios de Brasil. Se revisan encabezados, alias, contactos únicos, marca sin WhatsApp y teléfonos rechazados. Los historiales se quedan en los archivos | Excel duplicados y sin formato común | 3 |
| 3 | Reparto por sede, sin choques | Los dos celulares escriben a la línea de una sede: las conversaciones van a la pareja de esa sede. Un operador de otra sede intenta "Tomar" un chat ajeno y la interfaz le explica por qué no puede. Una administradora activa el desborde por consola y, con la pareja ocupada, el siguiente mensaje pasa a otro operador | Varios operadores atienden el mismo chat; sedes sin responsable | 3 |
| 4 | Respuesta con el repositorio | El operador escribe `/medicina-gyr` y envía la ficha oficial con su imagen; el lead pasa a "Informado". Se completa la ficha y, si es menor, se registra al tutor | Cada operador responde con sus propias notas | 3 |
| 5 | Nada queda olvidado | Una conversación se deja sin responder: al minuto vuelve sola a la cola y se reasigna | Chats que nadie atiende | 2 |
| 6 | Derivación | Se deriva a Plataforma; el sistema arma el mensaje con los datos completos | Derivaciones sin seguimiento | 2 |
| 7 | Cruce con inscritos | Se importa el Excel de inscritos: los leads pasan a "Inscrito" solos y se ven los casos dudosos | El cruce manual contra los Excel de Plataforma | 3 |
| 8 | Reportes | El informe diario de la jornada de la demo, ya calculado en el formato de la unidad (por funcionario y por sede), su consolidado y la descarga en Excel. Después, embudo por sede y carrera y perfil por sexo y edad, filtrando en vivo | Horas llenando y consolidando planillas a mano | 3 |
| 9 | Próximos pasos | Preparación del piloto: verificación del negocio en Meta, conexión de las líneas en coexistencia y autorización formal de datos | — | 1 |

### Preparación y ensayos (hasta el miércoles 23)

- [ ] Confirmar al menos un remitente autorizado de pruebas. Registrar un segundo dispositivo si está disponible para el escenario de rotación.
- [ ] Cargar los datos de ejemplo y respaldar la base para restaurarla entre ensayos.
- [ ] Bajar `asignacion.primera_respuesta_min` a 1 (y devolverlo a 10 después).
- [ ] Publicar al menos tres artículos con atajo: una ficha de carrera, una promoción vigente y una sede.
- [ ] Preparar el Excel de inscritos de ejemplo (con el formato real de Plataforma) con un caso por teléfono, uno por nombre y fecha de nacimiento, y uno dudoso.
- [ ] Cargar las parejas por sede y dejar el desborde apagado (se activa en vivo en el momento 3).
- [ ] Dejar abiertos el informe diario y su consolidado. Preparar el tablero de embudo y perfil si se mantiene en el guion.
- [ ] Verificar el túnel con URL fija y que el webhook de Meta apunte a ella.
- [ ] Grabar el video de respaldo del recorrido completo.

### Plan B

Si falla internet o Meta durante la demo, se muestra el video local para los pasos 3 a 6 y se sigue en vivo con los pasos 2, 7 y 8. Si la recepción real quedó pendiente el 23, rotular como simulada la parte grabada que use eventos sintéticos y explicar qué validación se obtuvo.

---

## 7. Riesgos de la construcción

| Riesgo | Señal temprana | Respuesta |
|---|---|---|
| Meta, túnel o remitente | Credencial de prueba vencida o callback caído | T-27 verifica la URL fija y el respaldo. T-28 comprueba el recorrido real con el entorno de prueba |
| Disponibilidad o demora de revisión | Primera entrega pendiente el 18 o dos personas sin disponibilidad el 19 y 20 | Recalcular la capacidad ese día y confirmar el guion que se puede ensayar |
| Integración de bandeja y asignación | Falla el reparto o una acción de P02 en el candidato | Comprobar permisos, reposición de cupo y avisos con dos sesiones |
| Cruce e informe | El 22 falta un resultado de T-11 que pueda conciliarse con el archivo y la ficha | Adelantar las pruebas con muestras, aplicar los recortes acordados y reconciliar el consolidado con el informe diario |
| Ensayo y entorno | El 23 no hay dos ensayos completos o respaldo utilizable | Congelar la versión estable y grabar antes de cerrar el día los segmentos comprobados |

---

## Historial de cambios

| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 2026-12-02 | Primer borrador: 33 tareas estimadas, plan por día, hitos, recorte y guion de la demo. |
| 0.2 | 2026-12-03 | Ajuste por los Excel reales (documento 06): T-09, T-10 y T-11 suben de horas; nuevas T-34 (alias) y T-35 (registrar gestión, deseable); T-26 usa los Excel reales; plan por día recalculado; colchón de 4 horas. |
| 0.3 | 2026-12-03 | Empezar limpio (RN-47): T-10 importa solo personas e intereses, con etiqueta de origen, sin historiales (5 → 4 h). |
| 0.4 | 2026-12-04 | T-01 y T-02 hechas; T-03 pasa al 4. Parejas por sede y desborde (T-15 +2 h, T-08 +0,5 h), respuestas desde la app (T-12 +1 h), informe diario en el formato de la unidad (T-23 +0,5 h, con la vista ya probada). Recortes 3 y 4 aplicados de antemano (T-21 −0,5 h, T-11 −1 h; candidatos por nombre parecido a T-32). Nueva T-36 (cierre de jornada, deseable). Plan por día recalculado; congelamiento el lunes 14; guion con reparto por sede e informe diario. |
| 0.5 | 2026-12-18 | Demostración el 26 y congelamiento propuesto el 23. T-07 integrada. T-12 en revisión. La aceptación real se completó tras publicar el PR #18. Reestimación del esfuerzo, dependencias y capacidad en dos frentes. [Calendario anterior](https://github.com/paoloEZ/CRM-RUMBO/blob/d6a434e/docs/05-backlog-demo/backlog-y-guion.md) de la demo prevista para el 16. |
| 0.6 | 2026-12-23 | T-18, T-34 y T-10 integradas en main. Saldo de trabajo actualizado y relevo de ingeniería documentado. |
