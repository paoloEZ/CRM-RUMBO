# Relevo de ingeniería de RUMBO CRM

Actualizado el **23 de diciembre de 2026**. El punto de partida funcional es `f6f24cc5c4705e02278c2cc7ac8230ff835ebfa6` en `main`, squash de T-18. Abre la siguiente rama desde el `origin/main` vigente. [Commit de referencia](https://github.com/paoloEZ/CRM-RUMBO/commit/f6f24cc5c4705e02278c2cc7ac8230ff835ebfa6)

Lee [AGENTS.md](../../AGENTS.md), [CONTRIBUTING.md](../../CONTRIBUTING.md) y el [backlog de la demo](backlog-y-guion.md). Este archivo registra el estado operativo del relevo. Las historias y reglas se mantienen en la [especificación funcional](../01-especificacion-funcional/especificacion-funcional.md).

La demostración sigue prevista para el **26 de diciembre** y el congelamiento propuesto para el **23**. Al corte quedan 10 tareas imprescindibles, con 27 horas-persona del presupuesto inicial. Paolo decide el candidato y el alcance que aún se puede ensayar. El 24 y el 25 se reservan para comprobaciones breves.

## Frente A · Comunicaciones y atención

| Estado | Tareas | Referencias |
|---|---|---|
| Integradas | T-07, T-12 y T-13. Conexión con Meta, recepción, deduplicación y envío con seguimiento de entrega. | [Recepción real](../guias/validacion-t12-meta.md) · [Envío real de T-13](../guias/envio-whatsapp.md#resultado-de-la-prueba-real) |
| Integradas | T-25, T-15 y T-16. Desborde configurable con bitácora, reparto transaccional y temporizadores de primera respuesta e inactividad. | [PR #21](https://github.com/paoloEZ/CRM-RUMBO/pull/21) · [PR #22](https://github.com/paoloEZ/CRM-RUMBO/pull/22) · [PR #23](https://github.com/paoloEZ/CRM-RUMBO/pull/23) |
| Integradas | T-17 y T-18. Avisos privados, pestañas, filtros, chat, ficha de solo lectura y compositor. | [PR #24](https://github.com/paoloEZ/CRM-RUMBO/pull/24) · [PR #28](https://github.com/paoloEZ/CRM-RUMBO/pull/28) · [Validación de T-18](../guias/aceptacion-t18-docker.md) |
| Siguiente | **T-33**, a cargo del nuevo ingeniero principal. | [Alcance y aceptación](#primera-asignación) |
| Pendientes | T-19, T-20, T-21 y T-22. T-19 puede partir de T-18. T-20 depende de T-33 y habilita los artículos y la derivación. | [Dependencias](backlog-y-guion.md#dependencias-y-trabajo-en-paralelo) |

T-18 pasó 213 pruebas en Docker sobre la base de T-34 y T-10. En su prueba manual, Paolo confirmó pestañas, filtros y ficha. Tras reconectar, el eco apareció como **Entregado** en el mismo chat sin recargar. Para la actuación en vivo reutiliza el WebSocket de T-17, la cookie de sesión vigente y los avisos privados de PostgreSQL que se entregan al confirmar la transacción. La bandeja y el chat recuperan su estado al reconectar.

## Frente B · Datos y reportes

- **T-34 integrada en `4f878da`.** Resuelve coincidencias exactas, alias y sugerencias de catálogo. Los alias se guardan por confirmación explícita. [PR #25](https://github.com/paoloEZ/CRM-RUMBO/pull/25) · [Validación de T-34](../guias/aceptacion-t34-docker.md)
- **T-10 integrada en `48cfedf`.** P09 importa contactos de Excel o CSV con vista previa, deduplicación y confirmación transaccional. Preserva datos existentes y la selección explícita de teléfonos probables. RN-47 deja los historiales fuera de la importación. [PR #26](https://github.com/paoloEZ/CRM-RUMBO/pull/26) · [Validación de T-10](../guias/aceptacion-t10-vista-previa.md)
- **T-11 en curso.** El PR #27 prepara el lector y el cruce exacto por CI, teléfono válido o nombre con fecha de nacimiento. Su rama proviene de la base de T-10. La persistencia de inscritos y la transición del lead quedan pendientes de T-20. El frente de datos puede avanzar con casos de cruce y revisar la compatibilidad con T-10 mientras el frente de bandeja termina T-33 y T-20. [PR #27](https://github.com/paoloEZ/CRM-RUMBO/pull/27)
- **T-23 y T-26 pendientes.** Se pueden preparar permisos de solo lectura de Metabase, casos del informe `rpt_jornada` y archivos ficticios en paralelo. La aceptación de T-23 y el conjunto final de T-26 necesitan completar y verificar T-11. [Backlog de reportes y datos de la demo](backlog-y-guion.md#2-backlog)

## Primera asignación

Implementar **Tomar**, **Transferir** y **Cerrar** en P02. Parte de T-18 y T-16. Consulta HU-06 a HU-08, RN-05 a RN-07, RN-14, RN-80 y RN-81. La disponibilidad del operador se trabaja en T-19 y la edición de la ficha en T-20. [Especificación](../01-especificacion-funcional/especificacion-funcional.md) · [Diseño de P02](../04-experiencia/experiencia-y-pantallas.md#3-la-bandeja-p02)

- **Tomar.** Respeta cola, sede, desborde, vencimiento y el permiso de administradora. La toma manual puede superar el tope. Dos solicitudes simultáneas deben producir un solo ganador y un aviso para la otra persona.
- **Transferir.** El operador transfiere conversaciones propias y la administradora puede transferir cualquiera. Permite elegir operador o cola. Si el destino está al tope, advierte y permite confirmar. Si se escribe un motivo, el destinatario lo ve como nota interna.
- **Cerrar.** Solo puede hacerlo el operador asignado o una administradora. Exige un motivo permitido. Si el contacto es prospecto, `resuelta` requiere sede y carrera. Al confirmar, el chat sale de la bandeja activa y se repone el cupo cuando corresponda.
- **Interfaz y verificación.** Explica por qué una acción no está disponible. Prueba permisos, concurrencia, historial de asignación, reposición de cupo y avisos después del commit. En Docker aislado, usa dos sesiones ficticias para comprobar que ambas bandejas cambian sin recargar.

Empieza por [la bandeja](../../frontend/src/pantallas/Bandeja.tsx), [el chat](../../frontend/src/pantallas/ChatConversacion.tsx), [los permisos de consulta](../../backend/app/modulos/bandeja/consulta.py), [el reparto](../../backend/app/modulos/bandeja/asignacion.py), [los temporizadores](../../backend/app/modulos/bandeja/temporizadores.py) y [los avisos](../../backend/app/modulos/bandeja/avisos.py). Conserva la autorización en el backend, las transacciones y `conversacion_asignacion` para mantener el historial que usan los reportes.

## Entorno y cierre de la demo

- Usa un worktree por tarea y un proyecto Docker con volumen y puertos propios. Preserva el checkout y la base existentes. En el último entorno verificado, Alembic informó `0002 (head)`. Cualquier cambio de esquema requiere una migración nueva. [Comandos de Docker en PowerShell](../guias/aceptacion-t18-docker.md)
- Trabaja con datos ficticios y credenciales fuera del repositorio. Mantén un responsable del generador y de los archivos derivados del backlog. RUMBO Connect sigue fuera de este trabajo.
- **T-27** prepara el entorno, el túnel con nombre y el respaldo. **T-28** reúne ambos frentes para los ensayos, la comprobación del plan alternativo y el video de respaldo.
- En T-28 queda la **prueba real de imagen desde el compositor de T-18**, con línea y destinatario de prueba autorizados. T-13 ya tiene evidencia real de envío de imagen. En T-18, la carga desde el nuevo compositor se comprobó con Meta simulada. [Evidencia de T-18](../guias/aceptacion-t18-docker.md#evidencia-de-la-rama)
