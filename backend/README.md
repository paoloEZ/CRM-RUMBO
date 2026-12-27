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

El motor se ejecuta al abrir una conversación de WhatsApp. Durante el horario de atención comprueba la señal de sesión, el estado y el tope. Aplica continuidad, equipo de sede y rotación con los parámetros vigentes. Una conversación sin candidato elegible queda en la cola.

Cuando una respuesta aceptada desde RUMBO o un eco de WhatsApp mueve una conversación a `esperando_prospecto`, el operador libera un cupo y el motor intenta completar ese cupo desde la cola. Primero busca en sus sedes, sin sede o en sedes sin equipo. Ordena por prioridad alta y antigüedad. Solo toma una conversación de otro equipo cuando está permitido el desborde y ese equipo carece de candidatos elegibles. Cada asignación actualiza la rotación y el historial en la misma transacción.

T-19 puede usar `bloquear_reparto(sesion)` antes de modificar la disponibilidad y la señal. Tras una transición efectiva a `disponible`, llama a `asignar_siguiente(sesion, operador_id)` en esa misma transacción. Devuelve el ID de la conversación que entró a la bandeja o `None`. El llamador confirma la transacción. Las futuras acciones que liberen capacidad y el reparto al abrir el horario pueden usar la misma función.

### Validación de T-15 en Docker

Usa PowerShell desde el worktree de T-15. El ejemplo levanta PostgreSQL y el backend con una configuración ficticia, un proyecto y un volumen propios.

~~~powershell
foreach ($rumboLinea in Get-Content -LiteralPath .env.example) {
    if ($rumboLinea -match '^([A-Z][A-Z_0-9]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
foreach ($rumboVariable in @('META_APP_SECRET', 'META_VERIFY_TOKEN', 'META_WHATSAPP_TOKEN', 'META_WHATSAPP_PHONE_NUMBER_ID', 'GEMINI_API_KEY', 'COMPOSE_PROFILES', 'COMPOSE_ENV_FILES')) {
    [Environment]::SetEnvironmentVariable($rumboVariable, $null, 'Process')
}
$env:COMPOSE_DISABLE_ENV_FILE = '1'
$env:DB_PORT = '15451'
$env:BACKEND_PORT = '18051'
$rumboT15Proyecto = 'rumbo-t15-manual-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboT15Compose = @('compose', '-p', $rumboT15Proyecto, '--env-file', '.env.example', '-f', 'compose.yaml')
docker @rumboT15Compose up -d --build --wait --wait-timeout 120 db backend
if ($LASTEXITCODE -ne 0) { throw 'Docker no pudo iniciar el entorno de T-15.' }
~~~

~~~powershell
docker @rumboT15Compose exec -T -e ENTORNO=pruebas backend pytest -vv -W error tests/test_asignacion.py 'tests/test_envio.py::test_respuesta_aceptada_reparte_cola'
~~~

La prueba del envío usa la API de RUMBO con una respuesta simulada de Meta y comprueba en PostgreSQL que la conversación atendida conserva su operador en `esperando_prospecto` y la siguiente queda asignada con historial. Las pruebas también verifican prioridad, antigüedad, desborde, el enlace de T-19 y el último cupo bajo concurrencia.

En Docker pasaron las 12 pruebas focalizadas, las 163 de la suite completa y los seis grupos SQL del esquema. Los tres casos simultáneos comprobaron los resultados después de confirmar las transacciones. Ruff y su verificación de formato también pasaron.

Cuando termines, puedes detener los contenedores y conservar el volumen de prueba.

~~~powershell
docker @rumboT15Compose stop backend db
~~~

## Temporizadores (T-16)

El plazo de primera respuesta empieza al asignar la conversación y usa `asignacion.primera_respuesta_min`. Solo cuenta el tiempo de atención de las franjas vigentes y omite feriados. El primer ciclo calcula también los plazos que quedaron sin registrar en asignaciones de una versión anterior.

Cuando vence una asignación sin respuesta humana, la conversación vuelve a la cola con prioridad alta. La migración `0002` añade `operador_excluido_id` para conservar la exclusión entre ciclos. El motor la aplica tanto en las asignaciones individuales como al repartir la cola y la limpia cuando se asigna a otro operador. El historial registra el vencimiento y la reasignación.

El backend ejecuta un ciclo al arrancar y luego cada minuto. Reparte la cola durante las franjas de atención y así recupera el reparto al abrir, incluso si arrancó con el horario abierto. El ciclo cierra además por inactividad según `cierre.inactividad_horas` (72 horas por defecto). Registra el fin de la asignación y el cambio del lead activo a `en_espera` en la misma transacción. Si un ciclo falla, el backend vuelve a intentarlo al siguiente minuto.

### Validación de T-16 en Docker

Ejecuta desde el worktree de T-16 en PowerShell. El proyecto es independiente y usa solo los valores ficticios de `.env.example`. El entorno `pruebas` mantiene inactiva la tarea automática para que los casos controlen el reloj.

~~~powershell
foreach ($rumboLinea in Get-Content -LiteralPath .env.example) {
    if ($rumboLinea -match '^([A-Z][A-Z_0-9]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
foreach ($rumboVariable in @(
    'META_APP_SECRET', 'META_VERIFY_TOKEN', 'META_WHATSAPP_TOKEN',
    'META_WHATSAPP_PHONE_NUMBER_ID', 'GEMINI_API_KEY',
    'COMPOSE_PROFILES', 'COMPOSE_ENV_FILES'
)) {
    [Environment]::SetEnvironmentVariable($rumboVariable, $null, 'Process')
}
$env:COMPOSE_DISABLE_ENV_FILE = '1'
$env:ENTORNO = 'pruebas'
$env:DB_PORT = '15454'
$env:BACKEND_PORT = '18054'
$rumboT16Proyecto = 'rumbo-t16-manual-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboT16Compose = @('compose', '-p', $rumboT16Proyecto, '--env-file', '.env.example', '-f', 'compose.yaml')
docker @rumboT16Compose up -d --build --wait --wait-timeout 120 db backend
if ($LASTEXITCODE -ne 0) { throw 'Docker no pudo iniciar el entorno de T-16.' }
~~~

~~~powershell
docker @rumboT16Compose exec -T backend alembic current
docker @rumboT16Compose exec -T backend pytest -vv -W error tests/test_temporizadores.py
~~~

Alembic debe mostrar `0002 (head)`. El resultado focalizado esperado es `11 passed`. Las pruebas usan PostgreSQL real y verifican el cálculo hábil, la exclusión persistente, la apertura de turno, la ejecución periódica y el cierre por inactividad.

La aceptación automatizada en Docker obtuvo 174 pruebas del backend y seis grupos SQL aprobados, con advertencias de pytest tratadas como errores. También pasaron Ruff y la comprobación de formato.

Para comprobar también la cadencia del backend, activa la tarea en el mismo proyecto aislado y filtra los registros después de un minuto.

~~~powershell
$env:ENTORNO = 'desarrollo'
$env:LOG_FORMATO = 'json'
$env:LOG_NIVEL = 'DEBUG'
docker @rumboT16Compose up -d --wait --wait-timeout 120 --force-recreate backend
if ($LASTEXITCODE -ne 0) { throw 'Docker no pudo iniciar el temporizador de T-16.' }
Start-Sleep -Seconds 60
docker @rumboT16Compose logs --no-color --since 2m backend |
    Select-String -SimpleMatch 'ciclo de temporizadores'
~~~

Deben aparecer dos ciclos separados por aproximadamente un minuto. En la comprobación de referencia se actualizó desde `0001` con una conversación ficticia existente. El primer ciclo la cerró como `sin_respuesta` y terminó su historial de asignación. El segundo ciclo conservó ese resultado.

Cuando termines, puedes detener los contenedores y conservar el volumen aislado.

~~~powershell
docker @rumboT16Compose stop backend db
~~~

## Avisos en tiempo real (T-17)

La bandeja consulta `GET /bandeja/conversaciones` para mostrar las conversaciones abiertas del usuario autenticado y el último mensaje visible. Los avisos de `/ws` actualizan esa vista y se muestran en pantalla. El navegador puede activar el sonido de nuevas asignaciones desde la bandeja.

El canal exige una sesión vigente del mismo origen. Los avisos llevan solo el tipo de evento. El backend dirige los cambios al operador correspondiente. En una reasignación reciben el aviso el operador anterior y el nuevo, cada uno actualiza su lista. Las transacciones que cambian estado llaman a `notificar(sesion, usuario_id, tipo)` antes de confirmar. PostgreSQL entrega el aviso cuando la transacción queda confirmada. La interfaz vuelve a consultar la lista al reconectarse. T-18 usa este mismo canal para refrescar el chat y la ficha.

### Validación de T-17 en Docker

Usa una ventana nueva de PowerShell desde el worktree de T-17 para conservar los argumentos del proyecto de prueba.

~~~powershell
foreach ($rumboLinea in Get-Content -LiteralPath .env.example) {
    if ($rumboLinea -match '^([A-Z][A-Z_0-9]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
foreach ($rumboVariable in @(
    'META_APP_SECRET', 'META_VERIFY_TOKEN', 'META_WHATSAPP_TOKEN',
    'META_WHATSAPP_PHONE_NUMBER_ID', 'GEMINI_API_KEY',
    'COMPOSE_PROFILES', 'COMPOSE_ENV_FILES'
)) {
    [Environment]::SetEnvironmentVariable($rumboVariable, $null, 'Process')
}
$env:COMPOSE_DISABLE_ENV_FILE = '1'
$env:ENTORNO = 'pruebas'
$env:DB_PORT = '15458'
$env:BACKEND_PORT = '18058'
$env:FRONTEND_PORT = '15158'
$rumboT17Proyecto = 'rumbo-t17-manual-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboT17Compose = @('compose', '-p', $rumboT17Proyecto, '--env-file', '.env.example', '-f', 'compose.yaml')
docker @rumboT17Compose up -d --build --wait --wait-timeout 140 db backend frontend
if ($LASTEXITCODE -ne 0) { throw 'Docker no pudo iniciar el proyecto aislado de T-17.' }
~~~

~~~powershell
docker @rumboT17Compose exec -T backend pytest -vv -W error tests/test_tiempo_real.py
docker @rumboT17Compose exec -T frontend npm run tipos
docker @rumboT17Compose exec -T frontend npm run build
docker @rumboT17Compose exec -T backend python scripts/crear_usuarios_prueba.py
~~~

En Docker se aprobaron 5 pruebas focalizadas y 179 del backend con advertencias tratadas como errores. También pasaron Ruff, la revisión de tipos y la compilación del frontend. En una prueba local con dos sesiones de Chrome vía Vite, los cuatro avisos se reflejaron en las bandejas correspondientes. El mensaje ficticio apareció en 1233 ms desde el inicio de la solicitud HTTP al webhook.

Abre `http://127.0.0.1:15158/bandeja` en una ventana normal y en una privada. Inicia sesión como `funcionario1@rumbo.test` y `funcionario2@rumbo.test` respectivamente, con la contraseña ficticia que acaba de mostrar el script de usuarios. Espera que ambas bandejas indiquen **En vivo**.

Ejecuta cada comando por separado y observa las bandejas antes de pasar al siguiente.

~~~powershell
docker @rumboT17Compose exec -T backend python scripts/probar_t17.py asignar
docker @rumboT17Compose exec -T backend python scripts/probar_t17.py mensaje
docker @rumboT17Compose exec -T backend python scripts/probar_t17.py reasignar
docker @rumboT17Compose exec -T backend python scripts/probar_t17.py cerrar
~~~

| Paso | Resultado en la bandeja |
|---|---|
| Asignar | El funcionario 1 ve el aviso y la conversación ficticia |
| Mensaje | El funcionario 1 ve el aviso y el texto del nuevo mensaje. El funcionario 2 sigue con la lista vacía |
| Reasignar | Ambos ven el aviso. La conversación sale de la bandeja 1 y aparece en la 2 |
| Cerrar | El funcionario 2 ve el aviso y la conversación desaparece de su lista |

Al terminar, detén los contenedores. El volumen aislado conserva la evidencia.

~~~powershell
docker @rumboT17Compose stop frontend backend db
~~~

## Bandeja, chat y ficha (T-18)

La bandeja separa **Me deben respuesta**, **Esperando al prospecto** y **Cola**. Los filtros aplican por línea, etapa del lead vigente y texto del contacto o del último mensaje. El chat muestra autor, hora, entrega y plazo de primera respuesta. La ficha de solo lectura incluye el lead vigente y el historial de conversaciones cerradas del contacto.

`GET /bandeja/conversaciones` conserva la lista de conversaciones activas propias. La interfaz solicita además la cola con `incluir_cola=true`. Su alcance sigue RN-06. `GET /bandeja/conversaciones/{id}` entrega las últimas 50 entradas. El parámetro `antes` pagina el chat y `anterior` abre una conversación cerrada del mismo contacto desde la conversación autorizada.

El compositor envía texto o una imagen PNG o JPEG de hasta 5 MB. Para un archivo local, el mismo POST de T-13 admite `imagen_base64` e `imagen_mime` y pide un ID de medio a Meta después de validar el operador, la línea y la ventana de 24 h. T-20 incorpora la edición de ficha, T-21 los artículos y atajos y T-33 las acciones sobre la conversación.

Los envíos, ecos de coexistencia y cambios de entrega publican `chat_actualizado` en la transacción de guardado. La interfaz también refresca tras el envío local y al restablecer el socket. Si el socket vence, la interfaz verifica la cookie vigente antes de conectar de nuevo. Un 401 descarta la vista privada y devuelve al ingreso.

Consulta los [comandos y pasos de validación en Docker](../docs/guias/aceptacion-t18-docker.md).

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
