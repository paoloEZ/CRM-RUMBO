# Contexto para retomar el trabajo (IA o persona)

Este archivo es el punto de entrada para quien continúe el proyecto: una IA (Claude, ChatGPT, Gemini u otra) o una persona. Explica **qué es Rumbo, dónde estamos, qué falta, cómo trabajamos y qué hay que mejorar**. Léelo completo antes de tocar código.

> Última actualización: 2026-12-18. Al cerrar cada tarea, actualiza la sección [Estado actual](#3-estado-actual).

---

## 1. Qué es Rumbo

- CRM para la unidad de Marketing y Telemarketing de **una universidad privada de Bolivia con 8 sedes**. El nombre de la universidad **no** va en el repositorio.
- Atiende los WhatsApp de las sedes (y luego Messenger e Instagram) desde una bandeja compartida. Asigna las conversaciones por sede, lleva la ficha del prospecto y su etapa (lead), importa los Excel de contactos e inscritos, deriva a Plataforma y calcula el informe diario de telemarketing.
- **Desarrollador único:** Paolo. La IA escribe código, pruebas y documentación. Paolo prueba en su PC (Windows + Docker Desktop) y decide.
- **Hito:** demostración institucional el **sábado 26 de diciembre de 2026**. El congelamiento propuesto es el miércoles 23. El plan está en `docs/05-backlog-demo/backlog-y-guion.md`.
- Todo se escribe en **español** (código, tablas, commits, documentación y conversación con Paolo).

## 2. Reglas que no se negocian

1. **El repositorio es público.** Nunca se suben datos personales (teléfonos, nombres, CI o correos reales), Excel reales ni secretos. El `.env` nunca se sube; `.env.example` lleva solo nombres de variables.
2. **La universidad es anónima.** Se mantienen las ciudades de las sedes, pero no el nombre de la institución en archivos, commits ni PR.
3. **Datos ficticios** en pruebas, semillas y demo: números `+5917000xxxx`, correos `@rumbo.test`, nombres como "Funcionario 1" o "Prueba Ficticia".
4. **Los registros (logs) nunca llevan** el texto de los mensajes, teléfonos ni nombres. Solo tipos, cantidades e identificadores internos.
5. **La IA no crea cuentas ni escribe credenciales** de Paolo (Meta, Cloudflare, etc.). Le da los pasos y él los hace.
6. **`main` siempre funciona.** No se integra código que no pasó las pruebas en Docker.

## 3. Estado actual

### Hecho (en `main`)

| Tarea | Qué quedó |
|---|---|
| T-01 | Monorepo, README, CONTRIBUTING, `.gitattributes`, `.gitignore` |
| T-02 | `compose.yaml`: PostgreSQL 16 + pgvector, backend, frontend, n8n, Metabase |
| T-03 | Alembic con el esquema v1.6 congelado (`backend/migraciones/`), roles de base, `scripts/recrear_base.py` |
| T-04 | FastAPI: configuración, sesión de base, `/salud`, logs JSON con id de solicitud, pytest, versiones fijas (`requirements.lock`) |
| T-05 | Inicio de sesión (cookie firmada, Argon2id, bloqueo tras 5 intentos), roles, bitácora, `scripts/crear_usuarios_prueba.py` |
| T-06 | React 19 + TypeScript + Vite 8: login, navegación por rol, barra superior, tema claro/oscuro, tokens CSS |
| T-07 | Conexión con Meta, webhook firmado y túnel filtrado. Integrada en `97b2cac` por el PR #14 |
| T-08 | Catálogos provisionales: 8 sedes, carreras, periodo 1/2027, parejas por sede (`scripts/cargar_catalogos.py`) |
| T-09 | Normalización de teléfonos RN-30 (`backend/app/nucleo/telefonos.py`, 34 pruebas) |
| T-12 | Recepción, persistencia, deduplicación y ecos de WhatsApp. Integrada por el PR #18, que reemplaza al #16 |

### Evidencia de T-12

Ver [evidencia y comandos de Docker aislado](docs/guias/aceptacion-t12-docker.md) y [resultado de la prueba real con un remitente autorizado](docs/guias/validacion-t12-meta.md).

### Próximas tareas técnicas

| Tarea | Horas | Notas para empezar |
|---|---|---|
| T-13 Envío de mensajes | 4 | `POST /{phone_number_id}/messages` de la Graph API (versión en `META_API_VERSION`). Texto e imagen. Guardar el `wamid` en `mensaje.externo_id`. Actualizar `estado_entrega` con los `statuses` del webhook (hoy `app/canales/meta/eventos.py` solo los cuenta). Rechazar el envío libre si `conversacion.ultimo_entrante_en` tiene más de 24 h (RN-16). Las personas con username pueden no tener teléfono: revisar en la documentación de Meta cómo enviar usando el BSUID. Al responder un operador: primera respuesta y RN-13 (ver `guardar_eco` como referencia). |
| T-17 Tiempo real | 2 | WebSocket (`/ws`, el proxy de Vite ya lo reenvía) para mensajes nuevos y asignaciones. `procesar()` en `recepcion.py` devuelve qué se guardó: es el punto para avisar. |
| T-25 Parámetros y usuarios | 1,5 | Los usuarios ya se crean por script (T-05). Falta un script para cambiar parámetros, incluido el **desborde (arranca apagado)**. |
| T-15 Motor de asignación | 7 | RN-01 a RN-04, RN-07, RN-80, RN-81. Equipo de la sede primero (pareja en `usuario_sede`), rotación con tope, cola por sede, continuidad y desborde según parámetro. Historial en `conversacion_asignacion`. Probar dos casos con PostgreSQL real, dos transacciones independientes y un punto de sincronización. Dos intentos sobre la misma conversación deben producir una sola asignación y un solo registro de historial. Con un operador elegible a un cupo del tope y el desborde apagado, dos conversaciones simultáneas deben dejar una asignada y otra en cola. Comprobar el estado y el historial tras confirmar ambas transacciones. Engancharlo cuando `guardar_entrante` abre una conversación nueva. |
| T-16, T-18, T-33, T-19, T-20, T-22, T-21, T-34, T-10, T-11, T-26, T-23, T-27, T-28 | | Ver el plan por día en `docs/05-backlog-demo/backlog-y-guion.md`. |

El plan del 18 de diciembre partió de 58,5 h hasta el congelamiento. Tras T-12, quedan 56,5 h presupuestadas en dos frentes. T-34 y la preparación de T-10 pueden independizarse de T-12.

## 4. Dónde está cada cosa

| Necesitas… | Mira |
|---|---|
| Qué debe hacer el sistema (historias HU-xx, reglas RN-xx, no funcionales RNF-xx) | `docs/01-especificacion-funcional/especificacion-funcional.md` (v0.8) |
| Tablas, columnas y por qué | `docs/02-modelo-de-datos/` (modelo v0.7, esquema v1.6, diccionario, pruebas SQL) |
| IA conversacional (Gemini, RAG) | `docs/03-diseno-ia/diseno-ia.md` (v0.4) |
| Pantallas (P01…P14), wireframes y sistema de diseño | `docs/04-experiencia/` (v0.3, `rumbo-tokens.json`) |
| Tareas, horas, dependencias, plan por día y guion de la demo | `docs/05-backlog-demo/` (v0.5) |
| Excel reales analizados y reglas de importación | `docs/06-datos-de-origen/` (los Excel reales **no** están en el repo) |
| Conectar WhatsApp paso a paso | `docs/guias/conectar-whatsapp.md` |
| Cómo levantar el backend, scripts, dependencias | `backend/README.md` |
| Cómo está hecho el frontend | `frontend/README.md` |
| Ramas, commits, convenciones | `CONTRIBUTING.md` |

Código:

```
backend/app/
├── main.py                    # crea la app; middleware de solicitudes y filtro del túnel
├── nucleo/                    # config, bd, logs, solicitudes, salud, texto, telefonos, tokens,
│                              # contrasenas, intentos, autenticacion, tunel
├── canales/meta/              # firma.py, webhook.py, eventos.py (lectura del JSON de Meta)
└── modulos/bandeja/           # recepcion.py (guardar lo que llega)
backend/scripts/               # recrear_base, cargar_catalogos, crear_usuarios_prueba, probar_meta, registrar_linea
backend/tests/                 # pytest; muestras_meta.py tiene notificaciones de ejemplo de Meta
frontend/src/                  # app/ (rutas, sesión, tema), api/, componentes/, pantallas/, estilos/
```

## 5. Flujo de trabajo por tarea

Es el método que se usó desde T-01. Funciona bien; mantenlo.

1. **Leer** la fila de la tarea en `docs/05-backlog-demo/backlog-y-guion.md` y las HU/RN que cita en la especificación. Si una regla es ambigua o contradice otra, **preguntar a Paolo antes de construir**.
2. **Rama** desde `main` actualizado: `t-13-envio`, `fix/<tema>`, `docs/<tema>`. Si conviene avanzar sobre una dependencia en revisión, conservar esa relación explícita. Tras un squash de la dependencia, preparar la rama desde `main` y aplicar solo los commits propios de la tarea antes de volver a probar.
3. **Implementar con pruebas.** Cada regla de negocio lleva su prueba. Las pruebas con base de datos usan el fixture `sesion` de `backend/tests/conftest.py`, que deshace todo al terminar.
4. **Documentar en el mismo PR:**
   - si cambia una regla, la especificación (con su historial de versiones al final);
   - si hay comandos nuevos, el README que corresponda o la guía;
   - el backlog: agregar el ID a `HECHAS` en `docs/05-backlog-demo/generar_backlog.py` y ejecutar `python docs/05-backlog-demo/generar_backlog.py`. **No editar a mano** `backlog-demo.csv` ni `backlog-y-guion.md`: se regeneran (el texto fijo está en `plantilla.md`).
5. **Revisar** antes del commit: `ruff format` y `ruff check` sobre los archivos tocados; en el frontend, `npm run tipos`. Buscar datos personales o el nombre de la universidad en el diff.
6. **Commit** en formato Conventional Commits, en español, con pie `Refs: T-xx, RN-xx` (ver `CONTRIBUTING.md`).
7. **Pull request** con dos secciones: **Qué cambia** y **Revisión**. Revisión es una lista que marca qué pruebas corrieron dónde y qué queda pendiente en Docker.
8. **Paolo prueba en Docker** y pega el resultado. Si algo falla, pega el registro completo: se diagnostica desde ahí.
9. **Squash merge** a `main` (un commit por tarea) y borrar la rama en GitHub.

Niveles de prueba:

| Qué | Dónde corre |
|---|---|
| Python puro (normalización, lectura de eventos, tokens) | En cualquier lado: `cd backend && python -m pytest tests/test_telefonos.py` |
| Con FastAPI o base de datos | En Docker: `docker compose exec backend pytest` |
| SQL del esquema | `docker compose exec db bash /esquema/pruebas/correr.sh` |
| Frontend | `docker compose exec frontend npm run tipos` y `npm run build` |

## 6. Cómo trabajar con Paolo

- Escribe en español, claro y sin jerga innecesaria. Explica el porqué de las decisiones.
- Paolo usa **Windows con PowerShell y Docker Desktop**. Dale comandos exactos y listos para copiar, en orden. Indica cuándo hay que reconstruir (`docker compose up -d --build backend`) y cuándo basta con reiniciar.
- Cuando falla algo, pide el registro completo y busca la causa real antes de proponer cambios. Ya pasó que una primera suposición (tzdata) no era la causa; la real era una versión nueva de opentelemetry.
- Al terminar cada tarea, dile: qué quedó, qué probar y cómo, y cuál es la siguiente.
- Las decisiones de producto son de Paolo. Si hay que elegir entre opciones razonables, preséntalas con una recomendación.

Problemas conocidos en su PC:

| Síntoma | Solución |
|---|---|
| Puerto 5432 prohibido (rango reservado de Hyper-V) | `DB_PORT=5433` en `.env` |
| Errores de containerd (`UtimesNanoAt`, `lease does not exist`) o tiempos absurdos en el build | Cerrar Docker Desktop, `wsl --shutdown`, abrir Docker y `docker builder prune -af`. Si sigue, desactivar "Use containerd for pulling and storing images". |
| `git pull` falla por archivos de versiones sin seguimiento | `Remove-Item` del archivo o `git restore`, y volver a hacer pull |
| El túnel cambió de URL y no llegan mensajes | `docker compose logs tunel` y actualizar la URL en Meta |

## 7. Decisiones ya tomadas

- **Equipo:** 8 sedes (Cochabamba con Campus Florida, Ivirgarzama, El Alto, Cobija, Santa Cruz, La Paz, Puerto Quijarro, Guayaramerín) y 8 operadores en 4 parejas: CBBA + Ivirgarzama, El Alto + Cobija, Santa Cruz + La Paz, Quijarro + Guayaramerín. Cada pareja atiende los WhatsApp de sus sedes (RN-80).
- **Desborde** (que otra pareja tome la cola de una sede): una administradora lo activa o desactiva; **arranca apagado** (RN-81).
- **Horarios** de atención y de fin de semana: provisionales, se pueden cambiar.
- **Coexistencia:** las líneas siguen en la app WhatsApp Business y en WhatsApp Web de una PC central. Lo que se responde desde ahí llega como eco y se guarda con autor `app` (RN-19). El historial previo no se importa (RN-47).
- **Informe diario** (formato de la unidad): lo calcula el CRM (vista `rpt_jornada`, RN-82).
- **Demo con datos ficticios**, y con cuentas y dispositivos que no son de la universidad (número de prueba de Meta, el celular de Paolo como destinatario).
- **Identidad en WhatsApp:** el BSUID (`user_id`) es la identidad; el teléfono puede no llegar (usernames de WhatsApp, 2026). El nombre de perfil nunca completa la ficha (RN-31).

## 8. Datos técnicos clave

- **Servicios** (`compose.yaml`): `db` (pgvector/pgvector:0.8.7-pg16), `backend` (Python 3.13, FastAPI, SQLAlchemy 2 síncrono, Alembic), `frontend` (React 19, TypeScript 6.0, Vite 8.4), `n8n`, `metabase`, `tunel` (cloudflared, perfil `tunel`).
- **Al arrancar**, el backend aplica migraciones y carga catálogos si la base está vacía.
- **Roles de base:** `crm_migraciones` (dueño del esquema `crm`), `crm_app` (el backend), `crm_automatizacion` (n8n), `metabase_lector`.
- **Versiones fijas:** `backend/requirements.lock` (se instala con `-c requirements.lock`) y `frontend/package-lock.json`. Para agregar una dependencia, ver `backend/README.md`.
- **Esquema:** el SQL congelado de la migración 0001 es la v1.6. Un cambio de esquema va como **migración nueva** (0002…); no se edita la 0001.
- **Sesión web:** cookie `rumbo_sesion` firmada con HMAC, HttpOnly, 12 h, renovada a mitad de vida. Dependencias `usuario_actual` y `requiere_rol(...)`.
- **Túnel:** por la URL pública solo pasa `/webhooks/` (filtro por el encabezado `CF-Ray`); login, API y documentación no quedan expuestos.
- **Meta:** Graph API v25.0; firma `X-Hub-Signature-256` verificada; campos `messages` y, con coexistencia, `smb_message_echoes`.
- **Fechas** en UTC en la base; se muestran en `America/La_Paz`.

## 9. Deuda técnica y mejoras pendientes

Nada de esto bloquea la demo, pero conviene tenerlo a la vista.

**Frontend**
- **Enrutador propio mínimo** (`app/rutas.tsx`) en lugar de React Router. Alcanza para la demo; si aparecen rutas con parámetros, rutas anidadas o carga diferida, cambiarlo por React Router. Las pantallas no dependen de él directamente.
- **Sin ESLint, Prettier ni pruebas.** `CONTRIBUTING.md` menciona `npm test` y ESLint/Prettier, pero no están configurados. Agregar al menos ESLint y Vitest con React Testing Library antes de que la bandeja (T-18) crezca.
- Sin manejo de estado global. Hoy alcanza con el contexto de sesión. Con la bandeja en tiempo real (T-17/T-18), evaluar un estado de servidor ordenado (por ejemplo TanStack Query) antes que estado manual.

**Backend**
- **Deuda de Ruff:** se corrigieron los avisos de `test_autenticacion.py` y `test_meta.py` señalados al revisar T-12. El resto del backend conserva deuda de estilo. Continuar el mantenimiento en PRs `chore` separados de las funciones nuevas. El código nuevo ya usa `Annotated[..., Depends(...)]`.
- **Bloqueo de intentos de inicio de sesión en memoria:** se pierde al reiniciar y no se comparte entre procesos. Para la demo (un proceso) basta; en producción, pasarlo a la base.
- **Recepción (T-12):**
  - no descarga imágenes ni audios (la tabla `media` espera una copia propia; la URL de Meta es temporal);
  - no calcula `abierta_fuera_de_horario` (va con el horario de atención, T-15 o T-16);
  - ignora las ediciones y los borrados hechos desde la app;
  - un eco a alguien que nunca escribió al CRM se descarta.
- **Meta:** el token temporal dura 24 h y el túnel rápido cambia de URL. Ambos se reemplazan en T-27 (token de usuario del sistema y túnel con nombre).

**Proceso**
- El backlog solo distingue "Hecha" y "Pendiente". Un PR abierto sigue como "Pendiente" hasta integrarse.
- La documentación interactiva de la API está en `http://localhost:8000/docs`. Úsala para revisar los endpoints antes de conectar pantallas.

## 10. Cómo usar este archivo con cada IA

- **Herramientas que leen el repositorio** (Claude Code, Codex, Gemini CLI, Cursor, etc.): abre la carpeta del proyecto. Varias leen `AGENTS.md` solas; Claude Code lee `CLAUDE.md`, que apunta aquí. Si no, pídele que lea este archivo primero.
- **Chat web** (ChatGPT, Gemini, Claude): si puede conectarse a GitHub, conéctalo a `paoloEZ/CRM-RUMBO`. Si no, pega este archivo y los documentos de la tarea que vas a hacer (la fila del backlog, las RN/HU que cita y los archivos de código involucrados).
- **Mensaje para arrancar** (cópialo):

  > Vas a continuar el desarrollo de Rumbo, un CRM. Lee `AGENTS.md` completo y respeta sus reglas, sobre todo las de privacidad. Estamos en la tarea T-__ del backlog. Antes de escribir código, dime en pocas líneas qué entendiste de la tarea, qué reglas (RN/HU) aplican, qué archivos vas a tocar y qué preguntas tienes. Trabaja en español.

- Si la IA agrega una línea de coautoría en los commits, que use la suya. Nada de tokens, contraseñas ni datos reales en el chat.
