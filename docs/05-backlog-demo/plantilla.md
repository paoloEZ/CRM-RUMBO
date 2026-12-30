# 05 · Backlog de la demo y guion

**CRM de Marketing y Telemarketing** · Versión 0.7 · 30 de diciembre de 2026

La demostración institucional tiene fecha tentativa del **lunes 4 de enero de 2027**. El congelamiento se propone para el **sábado 2 de enero**, tras los ensayos integrales y la grabación del respaldo. Paolo confirma ambas fechas y el candidato.

El backlog completo también está en [`backlog-demo.csv`](backlog-demo.csv), para importarlo a GitHub Projects, Trello, Jira o una hoja de cálculo. Las historias (`HU-xx`) y reglas (`RN-xx`) están en la [especificación funcional](../01-especificacion-funcional/especificacion-funcional.md); las pantallas (`Pxx`), en el [documento 04](../04-experiencia/experiencia-y-pantallas.md).

---

## 1. Estado y presupuesto

| Concepto | Valor |
|---|---|
| Alcance imprescindible | 28 tareas, 78 h-persona del presupuesto original |
| Integradas en el corte del 30 de diciembre | **26 tareas, 73 h-persona** |
| Saldo imprescindible | **T-27 y T-28, 5 h-persona** |
| Frente A, comunicaciones y atención | T-19, T-21 y T-22 ya integradas. Apoya la prueba operativa de T-28 |
| Frente B, datos y reportes | 5 tareas integradas, 16 h presupuestadas. Valida importaciones y reportes en T-28 |
| Fuera del calendario principal | 7 deseables (16,5 h) y la tarea de IA (5 h) |

El saldo se calcula con las estimaciones originales. La entrega de T-22 reportó 288 pruebas de backend en Docker. El relevo contiene los PR, los SHA y la coordinación del ensayo. [Evidencia de T-22](../guias/aceptacion-t22-docker.md) · [Relevo de ingeniería](handover.md)

---

## 2. Backlog

Las marcas indican integración en `main`. Las horas de las filas integradas conservan su estimación histórica. Las filas pendientes muestran el esfuerzo presupuestado al inicio del plan. La evidencia de T-12 está en [la nota de integración](../guias/aceptacion-t12-docker.md) y la [verificación real de Meta](../guias/validacion-t12-meta.md).

{{TABLA}}

---

## 3. Plan por día

{{DIAS}}

Las tareas integradas conservan sus fechas planificadas originales. Las fechas de T-27 y T-28 son los objetivos del calendario de cierre.

### Dependencias y trabajo en paralelo

- **T-27** es la dependencia pendiente de T-28. Paolo coordina la configuración de prueba, el túnel y el respaldo restorable con apoyo técnico.
- **Frente A.** T-19, T-21 y T-22 completan las dependencias de atención para el ensayo. En T-28 verifica el recorrido de bandeja, artículos y derivación sobre el candidato integral. [Aceptación de T-19](../guias/aceptacion-t19-docker.md) · [Aceptación de T-21](../guias/aceptacion-t21-docker.md) · [Aceptación de T-22](../guias/aceptacion-t22-docker.md)
- **Frente B.** T-11, T-23 y T-26 están integradas. Durante T-27 se puede preparar el guion de T-28-B con los Excel de T-26 y las verificaciones de P09 y P10. La aceptación se registra sobre el SHA del candidato integral. [Guion de datos ficticios](../guias/aceptacion-t26-datos-ficticios.md)
- **Coordinación.** Los dos frentes usan worktrees y proyectos Docker separados. El responsable de DOC-01 coordina los cambios del generador y sus derivados con el ingeniero principal.

### Hitos de control

| Fecha | Hito | Si no se cumple |
|---|---|---|
| Mié 30 dic | Preparar y comprobar el entorno y el respaldo de T-27 | Identificar el requisito pendiente y acordar con Paolo el margen de T-28 |
| Jue 31 dic y vie 1 ene | Margen para contingencias | Priorizar la restauración y la prueba del entorno |
| Sáb 2 ene | Dos ensayos, prueba real de imagen desde P02, restauración y video local. **Congelamiento propuesto** | Confirmar con Paolo qué pasos se pueden mostrar con el candidato y el respaldo |
| Dom 3 ene | Comprobación final de credenciales, túnel, dispositivos, guion y video | Usar los pasos del plan B ya ensayados |
| Lun 4 ene | **Demostración institucional tentativa** | Mostrar el respaldo si falla Meta o internet |

---

## 4. Orden de recorte

El alcance integrado en T-34 usa búsqueda exacta y alias. T-11 conserva las coincidencias por CI, teléfono válido o nombre y fecha de nacimiento. T-21 cubre artículos vigentes y atajos. T-23 cubre informe diario, consolidado y descarga en Excel. Las sugerencias por parecido, las versiones de artículos y los tableros de embudo y perfil quedan diferidos.

Si se acorta el ensayo, Paolo decide qué pasos mostrar en vivo y cuáles cubrir con el respaldo. Se mantienen los permisos, la ventana de 24 h, la deduplicación, el tope de asignación y los criterios de inscripción.

**Alcance mínimo:** importar contactos desde un Excel ficticio, verificar un mensaje entrante de prueba y responder desde la bandeja, demostrar asignación por sede y tope, completar la ficha mínima, cruzar inscritos y exportar el informe diario con su consolidado. El escenario de reserva conserva recepción simulada identificada como tal si todavía falta aceptación de Meta o falla el acceso en vivo. Los pasos extendidos se muestran solo después de ensayarlos.

---

## 5. Definición de terminado

Una tarea está terminada cuando:

- Cumple los criterios de aceptación de sus historias, **en el alcance de la demo** indicado.
- Las reglas de negocio que implementa tienen pruebas automatizadas (pytest), en especial RN-01 a RN-05, RN-12, RN-17, RN-30, RN-41, RN-43, RN-80 y RN-81, y las pruebas del esquema (`docs/02-modelo-de-datos/pruebas/`) siguen pasando.
- Corre con `docker compose up` desde un repositorio limpio.
- Los textos de la interfaz siguen la guía de voz del sistema de diseño Rumbo.
- Está integrada en `main` por squash del SHA aprobado, con la verificación del árbol integrado. [Procedimiento de integración](../guias/procedimiento-integracion-pr.md)

---

## 6. Guion de la demo (unos 20 minutos)

**Público:** las dos administradoras de marketing. **Objetivo:** que vean resueltos, con sus propios ejemplos, los problemas que hoy tienen, y que den el visto bueno para pasar a la etapa de iteración.

**Montaje:** dos navegadores con dos operadores conectados (por ejemplo, Paolo y una administradora como segunda operadora) y dos celulares que escriben al número de prueba como si fueran prospectos. En la demo, el parámetro de primera respuesta se baja a 1 minuto, para mostrar la reasignación sin esperar 10.

| # | Momento | Qué se muestra | Problema de hoy que resuelve | Min |
|---|---|---|---|---|
| 1 | Contexto | Los cinco problemas del diagnóstico, en una frase cada uno | — | 1 |
| 2 | Una sola base, en limpio | Se importan Excel ficticios con formatos representativos, incluido un formato de colegio con teléfonos ficticios de Brasil. Se revisan encabezados, alias, contactos únicos, marca sin WhatsApp y teléfonos rechazados. Los historiales se quedan en los archivos | Excel duplicados y sin formato común | 3 |
| 3 | Reparto por sede, sin choques | Los dos celulares escriben a la línea de una sede: las conversaciones van a la pareja de esa sede. Un operador de otra sede intenta "Tomar" un chat ajeno y la interfaz le explica por qué no puede. Una administradora activa el desborde por consola y, con la pareja ocupada, el siguiente mensaje pasa a otro operador | Varios operadores atienden el mismo chat; sedes sin responsable | 3 |
| 4 | Respuesta con el repositorio | El operador abre el selector con `/` e inserta un artículo vigente. Al enviar la respuesta, comprueba que el lead calificado pasa a **Informado**. Completa la ficha y registra al tutor si corresponde | Cada operador responde con sus propias notas | 3 |
| 5 | Nada queda olvidado | Una conversación se deja sin responder: al minuto vuelve sola a la cola y se reasigna | Chats que nadie atiende | 2 |
| 6 | Derivación | Se prepara el aviso a Plataforma y se registra su envío de prueba antes de cerrar la conversación como **Derivada** | Derivaciones sin seguimiento | 2 |
| 7 | Cruce con inscritos | Se importa el Excel de inscritos: los leads pasan a "Inscrito" solos y se ven los casos dudosos | El cruce manual contra los Excel de Plataforma | 3 |
| 8 | Reportes | El informe diario por funcionario y sede, el consolidado por rango y la descarga en Excel desde P10 | Horas llenando y consolidando planillas a mano | 3 |
| 9 | Próximos pasos | Preparación del piloto: verificación del negocio en Meta, conexión de las líneas en coexistencia y autorización formal de datos | — | 1 |

### Preparación y ensayos para el congelamiento propuesto

- [ ] Confirmar al menos un remitente autorizado de pruebas. Registrar un segundo dispositivo si está disponible para el escenario de rotación.
- [ ] Cargar los datos de ejemplo y respaldar la base para restaurarla entre ensayos.
- [ ] Bajar `asignacion.primera_respuesta_min` a 1 (y devolverlo a 10 después).
- [ ] Publicar al menos tres artículos con atajo: una ficha de carrera, una promoción vigente y una sede.
- [ ] Comprobar los tres Excel sintéticos de T-26 y el caso de revisión. [Guía de T-26](../guias/aceptacion-t26-datos-ficticios.md)
- [ ] Cargar las parejas por sede y dejar el desborde apagado (se activa en vivo en el momento 3).
- [ ] Dejar abiertos el informe diario y el consolidado de P10. Verificar el Excel contra `rpt_jornada`.
- [ ] Verificar el túnel con URL fija y que el webhook de Meta apunte a ella.
- [ ] Grabar el video de respaldo del recorrido completo.

### Plan B

Si falla internet o Meta durante la demo, se muestra el video local para los pasos 3 a 6 y se sigue en vivo con los pasos 2, 7 y 8. Rotula como simuladas las partes del respaldo que usen eventos sintéticos.

---

## 7. Riesgos de la construcción

| Riesgo | Señal temprana | Respuesta |
|---|---|---|
| Meta, túnel o remitente | Credencial de prueba vencida o callback caído | T-27 verifica la URL fija y el respaldo. T-28 comprueba el recorrido real con el entorno de prueba |
| Disponibilidad o demora de revisión | Falta confirmar el entorno o las personas que participarán en los dos ensayos | Acordar con Paolo el horario, el candidato y el guion que se puede ensayar |
| Integración de bandeja y asignación | Falla el reparto o una acción de P02 en el candidato | Comprobar permisos, reposición de cupo y avisos con dos sesiones |
| Cruce e informe | Los resultados de P09, el diario y el Excel exportado difieren | Reproducir el escenario aislado de T-26 y conciliar el efecto de la actividad del ensayo |
| Ensayo y entorno | Falta un ensayo o no se puede restaurar el respaldo el 2 de enero | Acordar con Paolo el alcance verificable del candidato y del video local |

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
| 0.7 | 2026-12-30 | Integraciones verificadas hasta T-22. Se consolidan los alcances de datos y reportes, el protocolo de squash y el calendario tentativo de enero. |
