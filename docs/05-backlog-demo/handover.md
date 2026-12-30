# Relevo de ingeniería de RUMBO CRM

Actualizado al corte del **30 de diciembre de 2026**, con T-22 integrada en `d3368b6`. Abre cada rama desde el `origin/main` vigente. [PR #36](https://github.com/paoloEZ/CRM-RUMBO/pull/36)

Lee [AGENTS.md](../../AGENTS.md), [CONTRIBUTING.md](../../CONTRIBUTING.md) y el [backlog de la demo](backlog-y-guion.md). Este archivo registra el estado operativo del relevo. Las historias y reglas se mantienen en la [especificación funcional](../01-especificacion-funcional/especificacion-funcional.md).

Quedan **T-27 y T-28**, con 5 horas-persona del presupuesto original. El corte registra 26 de 28 tareas imprescindibles integradas y 73 de las 78 horas-persona presupuestadas. La entrega de T-22 reportó 288 pruebas de backend en Docker. La demo tiene fecha tentativa del **4 de enero de 2027**, con congelamiento propuesto para el **2 de enero**. Paolo confirma el candidato y las fechas. [Evidencia de T-22](../guias/aceptacion-t22-docker.md)

## Frente A · Comunicaciones y atención

| Estado | Tareas | Referencias |
|---|---|---|
| Integradas | T-07, T-12 y T-13. Conexión con Meta, recepción, deduplicación y envío con seguimiento de entrega. | [Recepción real](../guias/validacion-t12-meta.md) · [Envío real de T-13](../guias/envio-whatsapp.md#resultado-de-la-prueba-real) |
| Integradas | T-25, T-15 y T-16. Desborde configurable con bitácora, reparto transaccional y temporizadores de primera respuesta e inactividad. | [PR #21](https://github.com/paoloEZ/CRM-RUMBO/pull/21) · [PR #22](https://github.com/paoloEZ/CRM-RUMBO/pull/22) · [PR #23](https://github.com/paoloEZ/CRM-RUMBO/pull/23) |
| Integradas | T-17 y T-18. Avisos privados, pestañas, filtros, chat, ficha de solo lectura y compositor. | [PR #24](https://github.com/paoloEZ/CRM-RUMBO/pull/24) · [PR #28](https://github.com/paoloEZ/CRM-RUMBO/pull/28) · [Validación de T-18](../guias/aceptacion-t18-docker.md) |
| Integrada | T-33. Tomar, transferir y cerrar desde P02 con historial y actualización después del commit. | [PR #30](https://github.com/paoloEZ/CRM-RUMBO/pull/30) · [Validación en Docker](../guias/aceptacion-t33-docker.md) |
| Integrada en `ca75ac5` | T-19. Disponibilidad, señal de sesión y desconexión manual. | [PR #34](https://github.com/paoloEZ/CRM-RUMBO/pull/34) · [Validación en Docker](../guias/aceptacion-t19-docker.md) |
| Integrada | T-20. Ficha editable, etapas del lead y contrato para la conciliación de inscritos. | [PR #31](https://github.com/paoloEZ/CRM-RUMBO/pull/31) · [Validación en Docker](../guias/aceptacion-t20-docker.md) |
| Integrada en `417a4b9` | T-21. Artículos vigentes, atajos del compositor y atribución al lead vigente. | [PR #35](https://github.com/paoloEZ/CRM-RUMBO/pull/35) · [Validación en Docker](../guias/aceptacion-t21-docker.md) |
| Integrada en `d3368b6` | T-22. Derivación a Plataforma por tipo y registro en la ficha. | [PR #36](https://github.com/paoloEZ/CRM-RUMBO/pull/36) · [Validación en Docker](../guias/aceptacion-t22-docker.md) |

T-18 pasó 213 pruebas en Docker sobre la base de T-34 y T-10. En su prueba manual, Paolo confirmó pestañas, filtros y ficha. Tras reconectar, el eco apareció como **Entregado** en el mismo chat sin recargar. Para la actuación en vivo reutiliza el WebSocket de T-17, la cookie de sesión vigente y los avisos privados de PostgreSQL que se entregan al confirmar la transacción. La bandeja y el chat recuperan su estado al reconectar.

## Frente B · Datos y reportes

- **T-34 integrada en `4f878da`.** Resuelve coincidencias exactas y por alias. Los alias se guardan por confirmación explícita. [PR #25](https://github.com/paoloEZ/CRM-RUMBO/pull/25) · [Validación de T-34](../guias/aceptacion-t34-docker.md)
- **T-10 integrada en `48cfedf`.** P09 importa contactos de Excel o CSV con vista previa, deduplicación y confirmación transaccional. Preserva datos existentes y la selección explícita de teléfonos probables. RN-47 deja los historiales fuera de la importación. [PR #26](https://github.com/paoloEZ/CRM-RUMBO/pull/26) · [Validación de T-10](../guias/aceptacion-t10-vista-previa.md)
- **T-11 integrada en `9bc0fb6`.** Cruza inscritos por CI, teléfono válido o nombre y fecha de nacimiento. P09 actualiza el lead del período y registra la transición en la misma transacción. [PR #27](https://github.com/paoloEZ/CRM-RUMBO/pull/27) · [Validación de T-11](../guias/avance-t11-cruce-inscritos.md)
- **T-23 integrada en `789c3a0`.** P10 muestra el diario, el consolidado y la descarga en Excel. `rpt_jornada` cuenta leads inscritos distintos y el consolidado distingue a funcionarios homónimos. [PR #32](https://github.com/paoloEZ/CRM-RUMBO/pull/32) · [Validación de T-23](../guias/aceptacion-t23-reportes.md)
- **T-26 integrada en `7d4c014`.** Tres Excel ficticios y una prueba integral de la importación, el cruce y el reporte. La entrega pasó 263 pruebas de backend. [PR #33](https://github.com/paoloEZ/CRM-RUMBO/pull/33) · [Guion de T-26](../guias/aceptacion-t26-datos-ficticios.md)

El frente B completó sus cinco tareas imprescindibles. Durante DOC-01, el ingeniero de datos mantiene temporalmente el generador, la plantilla y sus archivos derivados en coordinación con el ingeniero principal.

## Alcance de T-33

T-33 incorporó **Tomar**, **Transferir** y **Cerrar** en P02 sobre T-18 y T-16. Aplica HU-06 a HU-08, RN-05 a RN-07, RN-14, RN-80 y RN-81. [Especificación](../01-especificacion-funcional/especificacion-funcional.md) · [Diseño de P02](../04-experiencia/experiencia-y-pantallas.md#3-la-bandeja-p02)

- **Tomar.** Respeta cola, sede, desborde, vencimiento y el permiso de administradora. La toma manual puede superar el tope. Dos solicitudes simultáneas deben producir un solo ganador y un aviso para la otra persona.
- **Transferir.** El operador transfiere conversaciones propias y la administradora puede transferir cualquiera. Permite elegir operador o cola. Si el destino está al tope, advierte y permite confirmar. Si se escribe un motivo, el destinatario lo ve como nota interna.
- **Cerrar.** Solo puede hacerlo el operador asignado o una administradora. Exige un motivo permitido. Si el contacto es prospecto, `resuelta` requiere sede y carrera. Al confirmar, el chat sale de la bandeja activa y se repone el cupo cuando corresponda.
- **Interfaz y verificación.** Explica por qué una acción no está disponible. Prueba permisos, concurrencia, historial de asignación, reposición de cupo y avisos después del commit. En Docker aislado, usa dos sesiones ficticias para comprobar que ambas bandejas cambian sin recargar.

El [módulo de acciones](../../backend/app/modulos/bandeja/acciones.py) conserva la autorización en el backend, las transacciones y `conversacion_asignacion` para mantener el historial que usan los reportes.

## Entorno y cierre de la demo

- Usa un worktree por tarea y un proyecto Docker con volumen y puertos propios. Preserva el checkout y la base existentes. En la aceptación de T-22, Alembic informó `t23_precision_jornada (head)`. Cualquier cambio de esquema requiere una migración nueva. [Comandos de Docker en PowerShell](../guias/aceptacion-t18-docker.md)
- Trabaja con datos ficticios y credenciales fuera del repositorio. Mantén un responsable del generador y de los archivos derivados del backlog. RUMBO Connect sigue fuera de este trabajo.
- **T-27** queda por confirmar. Paolo coordina el entorno, el túnel con nombre y el respaldo restorable. **T-28** reúne ambos frentes cuando T-27 esté lista. Incluye dos ensayos, el plan B y el video de respaldo.
- En T-28 queda la **prueba real de imagen desde el compositor de T-18**, con línea y destinatario de prueba autorizados. T-13 ya tiene evidencia real de envío de imagen. En T-18, la carga desde el nuevo compositor se comprobó con Meta simulada. [Evidencia de T-18](../guias/aceptacion-t18-docker.md#evidencia-de-la-rama)
- **T-28-B** es la validación de datos dentro de T-28. Parte de los tres Excel de T-26 y compara P09, el cruce, el diario, el consolidado y la descarga. Comprueba el acceso de administradoras y el funcionamiento local del frente B con el plan B. Si el ensayo añade actividad de bandeja, concilia el incremento respecto del escenario aislado. La aceptación registrará el SHA del candidato, los resultados, las incidencias y la evidencia en `docs/guias/validacion-t28-datos.md`.

Para publicar, revisar e integrar un PR, sigue el [procedimiento de integración](../guias/procedimiento-integracion-pr.md). Registra el cierre en los archivos del backlog después de comprobar la integración en `main`.
