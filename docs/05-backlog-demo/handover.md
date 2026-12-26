# Relevo de ingeniería de RUMBO CRM

Actualizado tras integrar T-20 en `main`. Abre cada rama desde el `origin/main` vigente. [PR #31](https://github.com/paoloEZ/CRM-RUMBO/pull/31)

Lee [AGENTS.md](../../AGENTS.md), [CONTRIBUTING.md](../../CONTRIBUTING.md) y el [backlog de la demo](backlog-y-guion.md). Este archivo registra el estado operativo del relevo. Las historias y reglas se mantienen en la [especificación funcional](../01-especificacion-funcional/especificacion-funcional.md).

El plan fijó la demostración para el **26 de diciembre**, propuso congelar el **23** y reservó el 24 y el 25 para comprobaciones breves. Tras integrar T-20 quedan 8 tareas imprescindibles, con 19 horas-persona del presupuesto inicial. Paolo decide el candidato y el alcance que se ensaya.

## Frente A · Comunicaciones y atención

| Estado | Tareas | Referencias |
|---|---|---|
| Integradas | T-07, T-12 y T-13. Conexión con Meta, recepción, deduplicación y envío con seguimiento de entrega. | [Recepción real](../guias/validacion-t12-meta.md) · [Envío real de T-13](../guias/envio-whatsapp.md#resultado-de-la-prueba-real) |
| Integradas | T-25, T-15 y T-16. Desborde configurable con bitácora, reparto transaccional y temporizadores de primera respuesta e inactividad. | [PR #21](https://github.com/paoloEZ/CRM-RUMBO/pull/21) · [PR #22](https://github.com/paoloEZ/CRM-RUMBO/pull/22) · [PR #23](https://github.com/paoloEZ/CRM-RUMBO/pull/23) |
| Integradas | T-17 y T-18. Avisos privados, pestañas, filtros, chat, ficha de solo lectura y compositor. | [PR #24](https://github.com/paoloEZ/CRM-RUMBO/pull/24) · [PR #28](https://github.com/paoloEZ/CRM-RUMBO/pull/28) · [Validación de T-18](../guias/aceptacion-t18-docker.md) |
| Integrada | T-33. Tomar, transferir y cerrar desde P02 con historial y actualización después del commit. | [PR #30](https://github.com/paoloEZ/CRM-RUMBO/pull/30) · [Validación en Docker](../guias/aceptacion-t33-docker.md) |
| Implementada en worktree local | T-19. Disponibilidad, señal de sesión y desconexión manual. | [Validación en Docker](../guias/aceptacion-t19-docker.md) |
| Integrada | T-20. Ficha editable, etapas del lead y contrato para la conciliación de inscritos. | [PR #31](https://github.com/paoloEZ/CRM-RUMBO/pull/31) · [Validación en Docker](../guias/aceptacion-t20-docker.md) |
| Pendientes | T-21 y T-22. Pueden usar las etapas de T-20 para los artículos y la derivación. | [Dependencias](backlog-y-guion.md#dependencias-y-trabajo-en-paralelo) |

T-18 pasó 213 pruebas en Docker sobre la base de T-34 y T-10. En su prueba manual, Paolo confirmó pestañas, filtros y ficha. Tras reconectar, el eco apareció como **Entregado** en el mismo chat sin recargar. Para la actuación en vivo reutiliza el WebSocket de T-17, la cookie de sesión vigente y los avisos privados de PostgreSQL que se entregan al confirmar la transacción. La bandeja y el chat recuperan su estado al reconectar.

## Frente B · Datos y reportes

- **T-34 integrada en `4f878da`.** Resuelve coincidencias exactas, alias y sugerencias de catálogo. Los alias se guardan por confirmación explícita. [PR #25](https://github.com/paoloEZ/CRM-RUMBO/pull/25) · [Validación de T-34](../guias/aceptacion-t34-docker.md)
- **T-10 integrada en `48cfedf`.** P09 importa contactos de Excel o CSV con vista previa, deduplicación y confirmación transaccional. Preserva datos existentes y la selección explícita de teléfonos probables. RN-47 deja los historiales fuera de la importación. [PR #26](https://github.com/paoloEZ/CRM-RUMBO/pull/26) · [Validación de T-10](../guias/aceptacion-t10-vista-previa.md)
- **T-11 en curso.** El PR #27 prepara el lector y el cruce exacto por CI, teléfono válido o nombre con fecha de nacimiento. El frente de datos puede continuar la persistencia sobre el nuevo `main` y reutilizar `cambiar_etapa()` para confirmar **Inscrito** en la misma transacción del cruce. [PR #27](https://github.com/paoloEZ/CRM-RUMBO/pull/27) · [Contrato para el cruce](../guias/aceptacion-t20-docker.md#contrato-para-el-cruce-de-inscritos)
- **T-23 y T-26 pendientes.** Se pueden preparar permisos de solo lectura de Metabase, casos del informe `rpt_jornada` y archivos ficticios en paralelo. La aceptación de T-23 y el conjunto final de T-26 necesitan completar y verificar T-11. [Backlog de reportes y datos de la demo](backlog-y-guion.md#2-backlog)

## Alcance de T-33

T-33 incorporó **Tomar**, **Transferir** y **Cerrar** en P02 sobre T-18 y T-16. Aplica HU-06 a HU-08, RN-05 a RN-07, RN-14, RN-80 y RN-81. [Especificación](../01-especificacion-funcional/especificacion-funcional.md) · [Diseño de P02](../04-experiencia/experiencia-y-pantallas.md#3-la-bandeja-p02)

- **Tomar.** Respeta cola, sede, desborde, vencimiento y el permiso de administradora. La toma manual puede superar el tope. Dos solicitudes simultáneas deben producir un solo ganador y un aviso para la otra persona.
- **Transferir.** El operador transfiere conversaciones propias y la administradora puede transferir cualquiera. Permite elegir operador o cola. Si el destino está al tope, advierte y permite confirmar. Si se escribe un motivo, el destinatario lo ve como nota interna.
- **Cerrar.** Solo puede hacerlo el operador asignado o una administradora. Exige un motivo permitido. Si el contacto es prospecto, `resuelta` requiere sede y carrera. Al confirmar, el chat sale de la bandeja activa y se repone el cupo cuando corresponda.
- **Interfaz y verificación.** Explica por qué una acción no está disponible. Prueba permisos, concurrencia, historial de asignación, reposición de cupo y avisos después del commit. En Docker aislado, usa dos sesiones ficticias para comprobar que ambas bandejas cambian sin recargar.

El [módulo de acciones](../../backend/app/modulos/bandeja/acciones.py) conserva la autorización en el backend, las transacciones y `conversacion_asignacion` para mantener el historial que usan los reportes.

## Entorno y cierre de la demo

- Usa un worktree por tarea y un proyecto Docker con volumen y puertos propios. Preserva el checkout y la base existentes. En el último entorno verificado, Alembic informó `0002 (head)`. Cualquier cambio de esquema requiere una migración nueva. [Comandos de Docker en PowerShell](../guias/aceptacion-t18-docker.md)
- Trabaja con datos ficticios y credenciales fuera del repositorio. Mantén un responsable del generador y de los archivos derivados del backlog. RUMBO Connect sigue fuera de este trabajo.
- **T-27** prepara el entorno, el túnel con nombre y el respaldo. **T-28** reúne ambos frentes para los ensayos, la comprobación del plan alternativo y el video de respaldo.
- En T-28 queda la **prueba real de imagen desde el compositor de T-18**, con línea y destinatario de prueba autorizados. T-13 ya tiene evidencia real de envío de imagen. En T-18, la carga desde el nuevo compositor se comprobó con Meta simulada. [Evidencia de T-18](../guias/aceptacion-t18-docker.md#evidencia-de-la-rama)
