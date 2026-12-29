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

{{TABLA}}

---

## 3. Plan por día

{{DIAS}}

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
