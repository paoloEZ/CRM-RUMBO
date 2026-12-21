# Backend

API en **Python + FastAPI** sobre PostgreSQL 16. Recibe los webhooks de Meta, reparte las conversaciones, envía los mensajes, mantiene el tiempo real por WebSocket y llama a Gemini para las funciones de IA.

> La base (T-04) está lista: configuración, conexión a la base, `/salud`, registros estructurados y pruebas. Los módulos se suman desde T-05.

```
backend/
├── app/
│   ├── main.py              # crea la aplicación y monta los routers
│   ├── nucleo/              # config.py, bd.py, logs.py, solicitudes.py (middleware), salud.py, texto.py, telefonos.py, autenticacion.py
│   ├── canales/             # webhooks y envío: meta/ (firma, webhook, lectura de eventos); luego Facebook, Instagram, TikTok
│   ├── tiempo_real/         # WebSocket para bandeja y supervisión
│   └── modulos/             # uno por módulo funcional (docs/01, sección 3)
│       ├── bandeja/         # M1: recepcion.py (T-12)
│       ├── asignacion/      # M2: rotación, cola, temporizadores
│       ├── contactos/       # M3: contactos, leads, ficha
│       ├── repositorio/     # M4: artículos y atajos
│       ├── ia/              # M5: Gemini, RAG, validaciones
│       ├── derivaciones/    # M6
│       ├── importacion/     # M7: importador flexible, normalización, cruce
│       ├── reportes/        # M8: exportaciones (los tableros van en Metabase)
│       ├── admin/           # M9: usuarios, líneas, catálogos, parámetros
│       └── auditoria/       # M10
├── migraciones/             # Alembic: versions/ (migraciones) y sql/ (SQL congelado que ejecutan)
├── scripts/                 # Tareas sueltas: recrear_base.py, cargar_catalogos.py, crear_usuarios_prueba.py, probar_meta.py, registrar_linea.py
├── semillas/                # Datos provisionales que se cargan por script (sin datos personales)
├── tests/
├── pyproject.toml
└── Dockerfile
```

Cada módulo sigue el mismo patrón: `router.py` (endpoints), `servicio.py` (reglas de negocio), `modelos.py` (tablas) y `esquemas.py` (Pydantic).

## Base del backend

- **Configuración** (`app/nucleo/config.py`): se lee de las variables del `.env`. Si falta una obligatoria, el backend no arranca y dice cuál. Los secretos nunca se imprimen. En producción exige un `SECRETO_SESION` real de 32 caracteres o más.
- **Base de datos** (`app/nucleo/bd.py`): SQLAlchemy 2 con sesiones síncronas, conectado como `crm_app` y en UTC. Un endpoint pide su sesión con `Depends(obtener_sesion)`.
- **Salud** (`GET /salud`): versión, entorno, estado de la base y versión del esquema. Responde 503 si la base no contesta; Docker lo usa para marcar el contenedor como sano.
- **Registros** (`app/nucleo/logs.py`): una línea JSON por evento (o texto legible en desarrollo, `LOG_FORMATO=texto`), con el identificador de la solicitud. Cada solicitud HTTP queda registrada con método, ruta sin la query, estado y duración; la respuesta lleva el encabezado `X-Request-ID`. Nunca se registran textos de mensajes, teléfonos ni nombres.
- **Inicio de sesión** (`app/nucleo/autenticacion.py`): `POST /auth/ingresar`, `POST /auth/salir`, `GET /auth/yo`. La sesión va en una cookie HttpOnly firmada que vence a las 12 horas (`SESION_HORAS`) y se renueva sola mientras se usa. Contraseñas con Argon2id, de 10 caracteres como mínimo. Tras 5 intentos fallidos, el correo queda bloqueado 15 minutos. El mensaje de error es siempre el mismo, para no revelar qué correos existen. Ingresos, fallos, bloqueos y salidas quedan en la bitácora.
- **Permisos**: un endpoint pide sesión con `Depends(usuario_actual)` o un rol con `Depends(requiere_rol("administradora", "admin_tecnico"))`. El usuario se vuelve a leer en cada solicitud: desactivarlo corta su sesión de inmediato.
- **Recepción de WhatsApp** (`app/canales/meta/` y `app/modulos/bandeja/recepcion.py`): `POST /webhooks/meta` verifica la firma, lee la notificación y guarda cada mensaje en su propia transacción. El contacto se reconoce por su BSUID o por el teléfono; una conversación abierta por contacto y línea; los mensajes repetidos se guardan una vez; las respuestas desde la app (coexistencia) quedan con autor `app`. El historial que Meta sincroniza y los estados de entrega no se guardan aquí. Las líneas se registran con `scripts/registrar_linea.py`. Pruebas con notificaciones de ejemplo en `tests/muestras_meta.py`.
- **Envío de WhatsApp (T-13)**: responder con texto o imagen desde una conversación asignada, con validación de la ventana de 24 horas y seguimiento de entrega en el webhook. Ver [guía de envío](../docs/guias/envio-whatsapp.md).
- **Errores**: un error no controlado responde 500 con un mensaje genérico y el `id_solicitud`, para buscarlo en los registros.
- **Documentación de la API**: http://localhost:8000/docs (desactivada en producción).

### Dependencias

- `requirements.txt` y `requirements-dev.txt` dicen **qué** se usa, con rangos de versión.
- `requirements.lock` fija **qué versión exacta** se instala. La imagen lo usa como restricción, así que dos instalaciones en días distintos quedan iguales. El 4/12/2026, una versión nueva de opentelemetry-api rompió FastAPI de un día para otro; esto lo evita.
- Para agregar o actualizar una dependencia, editar `requirements.txt` o `requirements-dev.txt` según su uso, reconstruir (`docker compose build backend`), correr las pruebas y regenerar el archivo de versiones:

  ```bash
  docker compose exec backend sh -c "pip freeze > /app/requirements.lock"
  ```

### Pruebas y estilo

```bash
docker compose exec backend pytest          # todas las pruebas, incluida la integración con la base
docker compose exec backend ruff check .    # estilo y errores comunes
docker compose exec backend ruff format .   # formato
```

Las pruebas que necesitan la base se saltan solas si no hay conexión.

## Migraciones

El esquema de la base se maneja con **Alembic**. Las migraciones corren como `crm_migraciones`, el dueño del esquema `crm`, con la URL de `DATABASE_URL_MIGRACIONES`. La tabla de versiones de Alembic también vive en `crm`.

- **Al levantar el backend** (`docker compose up`), el contenedor aplica primero las migraciones pendientes (`alembic upgrade head`) y después arranca la API.
- **La migración `0001`** crea el esquema de diseño v1.6 completo: 43 tablas, 4 vistas de reporte, funciones, triggers y datos iniciales. También da los permisos (Metabase solo lee las vistas `rpt_*`; el backend no puede modificar la bitácora). Ejecuta los archivos de `migraciones/sql/` en una sola transacción: si algo falla, no queda nada a medias.
- **Para empezar de cero** (borra todos los datos del CRM, no los de n8n ni Metabase, y vuelve a cargar los catálogos provisionales; con `--sin-catalogos` los deja vacíos):

  ```bash
  docker compose exec backend python scripts/recrear_base.py --si
  ```

  Se niega a correr si `ENTORNO=produccion`.

## Usuarios de prueba

```bash
docker compose exec backend python scripts/crear_usuarios_prueba.py
```

Crea 8 operadores (`funcionario1@rumbo.test` a `funcionario8@rumbo.test`, con los nombres "Funcionario 1" a "Funcionario 8" del formato del informe diario), 2 administradoras (`administradora1@`, `administradora2@`) y un administrador técnico (`admin@rumbo.test`). Genera una contraseña al azar y la muestra una sola vez; con `--contrasena "..."` se elige. Al final asigna las parejas por sede. No corre en producción.

## Parámetros de atención (T-25)

El script requiere una administradora o un administrador técnico activo. Pide la contraseña en la terminal y registra cada cambio efectivo en la bitácora. En la demo se pueden cambiar los parámetros de asignación y el cierre por inactividad. El desborde empieza apagado.

Ejecutar desde el repositorio con Docker levantado. Usa los usuarios ficticios creados por `crear_usuarios_prueba.py` para el ensayo:

```powershell
docker compose exec backend python scripts/configurar_parametros.py --usuario administradora1@rumbo.test listar
docker compose exec backend python scripts/configurar_parametros.py --usuario administradora1@rumbo.test cambiar asignacion.desborde_activo true
docker compose exec backend python scripts/configurar_parametros.py --usuario administradora1@rumbo.test cambiar asignacion.desborde_activo false
docker compose exec backend python scripts/configurar_parametros.py --usuario administradora1@rumbo.test cambiar asignacion.primera_respuesta_min 1
docker compose exec backend python scripts/configurar_parametros.py --usuario administradora1@rumbo.test cambiar asignacion.primera_respuesta_min 10
```

Los valores usan sintaxis JSON: `true`, `false` o un número entero según la clave. Usa una terminal interactiva para ingresar la contraseña. En proyectos Compose aislados, agrega el mismo nombre de proyecto y archivo de entorno que usaste para iniciarlos.

## Asignación automática (T-15)

La primera versión del motor se ejecuta al abrir una conversación de WhatsApp. Durante el horario de atención verifica la señal de sesión, el estado y el tope de cada candidato. Aplica continuidad, equipo de sede y rotación según los parámetros vigentes. El desborde empieza apagado en una base nueva. Cuando falta un candidato elegible, la conversación queda en la cola.

La asignación, la hora de rotación y el historial se escriben en la misma transacción que la recepción. Un candado transaccional de PostgreSQL serializa las decisiones para que cada intento lea la carga que confirmó el anterior. El historial registra el motivo como rotación, continuidad o desborde. Los mensajes abiertos fuera de horario quedan identificados para supervisión.

Las pruebas se ejecutaron con puertos y volumen propios y datos ficticios. Ruff y la suite completa de pytest con advertencias como errores pasaron. La suite obtuvo 157 pruebas aprobadas. Los dos casos de concurrencia usan conexiones independientes, sincronizan el inicio y comprueban el estado y el historial después de confirmar ambas transacciones.

En un proyecto Docker de pruebas con el desborde inicialmente apagado, reproduce las pruebas focalizadas así.

~~~powershell
docker compose exec -T -e ENTORNO=pruebas backend pytest -ra -W error tests/test_asignacion.py
~~~

T-15 sigue en desarrollo. Falta conectar el reparto de la cola cuando se libera un cupo y dejar listo el punto de entrada que usará T-19 al pasar a disponible.

## Catálogos provisionales

Al arrancar con la base vacía, el backend carga los catálogos de `semillas/catalogos_provisionales.json` (T-08):

- las 8 sedes, con Campus Florida como alias de Cochabamba;
- las 9 carreras que aparecen en los Excel de ejemplo, y provisionalmente todas en todas las sedes, presencial;
- el periodo 1/2027 (captación del 1/9/2026 al 28/2/2027);
- alias de sedes y carreras vistos en los Excel;
- las parejas por sede, con los usuarios ficticios `funcionario1@rumbo.test` a `funcionario8@rumbo.test`.

Los equipos solo se asignan a usuarios que ya existen: después de crear los usuarios (T-05), se vuelve a correr el cargador. Se puede correr las veces que haga falta, porque actualiza sin duplicar:

```bash
docker compose exec backend python scripts/cargar_catalogos.py          # cargar o actualizar
docker compose exec backend python scripts/cargar_catalogos.py --sql    # ver el SQL sin aplicarlo
```

Cuando la unidad cargue la oferta real, se reemplaza el archivo (o se edita desde la administración, HU-37) y se vuelve a correr.

### Cómo cambiar el esquema

1. Crear una migración nueva: `docker compose exec backend alembic revision -m "agregar x a y"`. Se numera sola a continuación de la última.
2. Escribir el cambio en `upgrade()` con `op.execute("...")` o con las operaciones de Alembic, y su reversa en `downgrade()`.
3. Reflejar el cambio en el diseño: `docs/02-modelo-de-datos/esquema_v1.sql` (referencia), el modelo lógico y, si aplica, la especificación. Agregar o ajustar sus pruebas en `docs/02-modelo-de-datos/pruebas/`.
4. Nunca editar una migración ni un archivo de `migraciones/sql/` que ya esté en `main`: el SQL de `0001_esquema_inicial.sql` está congelado.

Comandos útiles:

```bash
docker compose exec backend alembic current          # versión aplicada
docker compose exec backend alembic history          # lista de migraciones
docker compose exec backend alembic upgrade head --sql   # ver el SQL sin aplicarlo
```
