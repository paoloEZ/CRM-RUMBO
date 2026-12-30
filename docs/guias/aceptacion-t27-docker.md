# T-27 · Entorno y respaldo de la demo

La demo usa PostgreSQL, el backend sin recarga y un frontend estático. El navegador se conecta a la laptop. El túnel con nombre tiene un origen que solo atiende `/webhooks/meta`.

Usa Docker Desktop con contenedores Linux y Compose 2.24.4 o posterior. Ejecuta los pasos en PowerShell desde el worktree de T-27. Usa únicamente datos ficticios en el proyecto que vas a respaldar. Conserva el respaldo y los archivos de entorno fuera de ubicaciones compartidas.

## 1. Arrancar la demo local

```powershell
function Nuevo-EntornoDemo($proyecto, $puertoDb, $puertoApi, $puertoWeb, $base = 'crm') {
    $archivo = ".env.$proyecto"
    if (Test-Path -LiteralPath $archivo) { throw 'Elige un proyecto nuevo.' }
    $claves = @(
        'POSTGRES_PASSWORD', 'CRM_MIGRACIONES_PASSWORD', 'CRM_APP_PASSWORD',
        'CRM_AUTOMATIZACION_PASSWORD', 'METABASE_LECTOR_PASSWORD',
        'N8N_DB_PASSWORD', 'METABASE_DB_PASSWORD', 'SECRETO_SESION', 'N8N_ENCRYPTION_KEY'
    )
    $valores = foreach ($clave in $claves) { "$clave=$([guid]::NewGuid().ToString('N'))" }
    $valores + @(
        'ENTORNO=desarrollo', "DB_PORT=$puertoDb", "BACKEND_PORT=$puertoApi", "FRONTEND_PORT=$puertoWeb",
        "RUMBO_DEMO_BASE=$base", 'GEMINI_API_KEY=', 'META_APP_SECRET=', 'META_VERIFY_TOKEN=',
        'META_WHATSAPP_TOKEN=', 'META_WHATSAPP_PHONE_NUMBER_ID='
    ) | Set-Content -LiteralPath $archivo -Encoding ascii
    $archivo
}

$proyectoDemo = 'rumbo-demo-t27-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$entornoDemo = Nuevo-EntornoDemo $proyectoDemo 15597 18197 15297
$demo = @('compose', '--env-file', $entornoDemo, '-p', $proyectoDemo, '-f', 'compose.yaml', '-f', 'compose.demo.yaml')
docker @demo config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Revisa la configuración de la demo.' }
docker @demo up -d --build --wait --wait-timeout 160 db backend frontend
if ($LASTEXITCODE -ne 0) { throw 'No arrancó el entorno de la demo.' }
docker @demo exec -T backend python scripts/crear_usuarios_prueba.py
docker @demo exec -T frontend nginx -t
docker @demo exec -T backend alembic current
Invoke-RestMethod http://127.0.0.1:15297/api/salud
```

Ajusta los puertos si ya están ocupados y usa el mismo puerto web en las comprobaciones. Abre [Bandeja](http://127.0.0.1:15297/bandeja) con un operador ficticio. Comprueba que la bandeja indica **En vivo** y que una administradora puede abrir P10. Para cargar los Excel y ejecutar el [guion de T-26](aceptacion-t26-datos-ficticios.md), configura `ENTORNO=pruebas` en el archivo del proyecto y vuelve a aplicar Compose antes de preparar los datos.

El parámetro `ENTORNO=desarrollo` conserva los temporizadores y permite la sesión HTTP local. Usa `ENTORNO=pruebas` en un proyecto de aceptación cuando necesites medir resultados sin los temporizadores. Compose da prioridad a las variables de la consola, así que usa una sesión sin variables heredadas de otro proyecto. [Precedencia en Compose](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)

Si Docker informa que agotó sus subredes automáticas, revisa las redes con `docker network ls` y `docker network inspect`. Crea un archivo local ignorado, como `.env.red-demo.yaml`, con una subred privada libre y agrega `-f .env.red-demo.yaml` a las opciones de Compose. Usa una subred distinta para cada proyecto simultáneo.

```yaml
networks:
  default:
    ipam:
      config:
        - subnet: 10.207.27.0/28
```

## 2. Crear y restaurar el respaldo

Guarda el respaldo desde el entorno con datos ficticios antes de incorporar una línea de WhatsApp o los mensajes de un dispositivo real. El archivo incluye los datos del CRM y los usuarios de prueba. Conserva su huella SHA-256 junto con el registro del ensayo.

```powershell
$rutaRespaldo = Read-Host 'Ruta de un archivo .dump nuevo fuera del repositorio'
$respaldo = ./infra/demo/respaldo.ps1 -Accion Crear -Proyecto $proyectoDemo -Entorno $entornoDemo -Archivo $rutaRespaldo
$respaldo
```

El script usa el formato personalizado de PostgreSQL para conservar el esquema, las extensiones, los datos y los permisos de sus objetos. Usa archivos en el contenedor y copia el binario con Docker. Para la restauración usa un archivo de este mismo entorno de confianza. [pg_dump](https://www.postgresql.org/docs/16/app-pgdump.html) · [pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html)

Prepara otro proyecto con puertos libres. Arranca solo su base para crear los roles y sus claves locales. La restauración crea `crm_respaldo` y carga el archivo en una transacción.

```powershell
$proyectoRestaurado = 'rumbo-demo-restaurado-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$entornoRestaurado = Nuevo-EntornoDemo $proyectoRestaurado 15598 18198 15298 'crm_respaldo'
$restaurado = @('compose', '--env-file', $entornoRestaurado, '-p', $proyectoRestaurado, '-f', 'compose.yaml', '-f', 'compose.demo.yaml')
docker @restaurado up -d --wait --wait-timeout 100 db
if ($LASTEXITCODE -ne 0) { throw 'No arrancó la base de recuperación.' }
./infra/demo/respaldo.ps1 -Accion Restaurar -Proyecto $proyectoRestaurado -Entorno $entornoRestaurado -Archivo $rutaRespaldo -Sha256 $respaldo.SHA256
docker @restaurado up -d --build --wait --wait-timeout 160 backend frontend
if ($LASTEXITCODE -ne 0) { throw 'No arrancó el entorno restaurado.' }
Invoke-RestMethod http://127.0.0.1:15298/api/salud
```

Abre [Bandeja](http://127.0.0.1:15298/bandeja) en el entorno restaurado. Inicia sesión con el mismo usuario ficticio, compara el chat y el reporte de la jornada con el origen y registra el resultado. Conserva las imágenes y el volumen restaurado en la laptop. Después del ensayo, puedes detenerlo con `docker @restaurado stop` y volver a arrancarlo con las imágenes locales mediante `docker @restaurado up -d --no-build --pull never db backend frontend`.

## 3. Activar la URL fija para WhatsApp

Paolo realiza este paso con el portafolio, la aplicación, la WABA, la línea y los dispositivos autorizados de prueba.

1. En Cloudflare, crea un túnel administrado de forma remota y publica un nombre DNS de prueba de tu dominio. Dirige su ruta `/webhooks/meta` al servicio HTTP `frontend:8081`. Guarda solo el token del conector en `.env.tunel-demo-token` dentro del worktree. Compose lo monta como archivo de solo lectura. [Crear un túnel en Cloudflare](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/) · [Token por archivo](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/configure-tunnels/run-parameters/)
2. Prepara un proyecto distinto para WhatsApp y completa `META_APP_SECRET`, `META_VERIFY_TOKEN`, `META_WHATSAPP_PHONE_NUMBER_ID` y `META_WHATSAPP_TOKEN` en su archivo de entorno. Usa un usuario del sistema con acceso a la WABA y un token de mensajería vigente durante los ensayos y la demostración. [Tokens de usuario del sistema](https://developers.facebook.com/docs/business-management-apis/system-users/install-apps-and-generate-tokens/) · [WhatsApp Cloud API](https://www.postman.com/meta/whatsapp-business-platform/documentation/wlk6lh4/whatsapp-cloud-api)

   ```powershell
   $proyectoMeta = 'rumbo-demo-meta-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
   $entornoMeta = Nuevo-EntornoDemo $proyectoMeta 15607 18207 15307
   notepad $entornoMeta
   ```
3. Levanta el conector con las opciones del proyecto de prueba para WhatsApp. Comprueba en Cloudflare que el túnel esté sano. Registra la línea de prueba.

   ```powershell
   $meta = @('compose', '--env-file', $entornoMeta, '-p', $proyectoMeta, '-f', 'compose.yaml', '-f', 'compose.demo.yaml')
   docker @meta --profile tunel-demo up -d --build --wait db backend frontend tunel-demo
   docker @meta exec -T backend python scripts/registrar_linea.py --sede Cochabamba --prueba
   ```

4. Registra `https://<nombre-de-prueba>/webhooks/meta` en la aplicación de Meta con el mismo token de verificación. Confirma la suscripción a `messages` y a la WABA de prueba. La ruta pública `/webhooks/meta` sin desafío válido debe responder 403. `/`, `/salud`, `/api/auth/ingresar` y `/ws` deben responder 404. Reinicia `tunel-demo`, espera que Cloudflare lo muestre sano y confirma que la misma URL funciona. [Configuración de WhatsApp en Rumbo](conectar-whatsapp.md#5-recibir-mensajes-túnel-y-webhook)
5. Detén el conector con `docker @meta --profile tunel-demo stop tunel-demo` cuando termine la prueba.

## Evidencia local

- Pasaron 288 pruebas de backend en un proyecto de regresión aislado. La imagen de la demo compiló TypeScript y Vite. `nginx -t` confirmó su configuración.
- La interfaz estática sirvió el frontend, la API y el WebSocket autenticado. El origen del túnel devolvió 404 para las rutas privadas. El webhook local respondió al desafío, rechazó una notificación sin firma y persistió una notificación ficticia firmada.
- La restauración conservó la huella del archivo y reprodujo 3 contactos, 1 lead, 4 conversaciones, 4 mensajes y 11 usuarios. Los roles restaurados permitieron entrar a la bandeja y descargar el Excel de P10. El entorno restaurado reinició con imágenes locales y Alembic en `t23_precision_jornada`.
- El conector fijado admite `--token-file`. Quedan pendientes la activación y la verificación de la URL fija en Cloudflare y Meta con las cuentas de prueba autorizadas.
