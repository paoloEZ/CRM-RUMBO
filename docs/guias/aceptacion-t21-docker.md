# Aceptación de T-21 · Artículos y atajos

Ejecuta la validación desde el worktree de T-21 con PowerShell y Docker Desktop. El proyecto usa PostgreSQL y volúmenes propios. Trabaja con datos ficticios y conserva vacías las credenciales de Meta.

## Arranque y pruebas

```powershell
foreach ($linea in Get-Content -LiteralPath '.env.example') {
    if ($linea -match '^([A-Z_][A-Z_0-9]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
foreach ($nombre in @('COMPOSE_PROFILES', 'COMPOSE_ENV_FILES', 'COMPOSE_FILE', 'META_API_VERSION')) {
    [Environment]::SetEnvironmentVariable($nombre, $null, 'Process')
}
$env:COMPOSE_DISABLE_ENV_FILE = '1'
$env:ENTORNO = 'pruebas'
$env:DB_PORT = '15489'
$env:BACKEND_PORT = '18089'
$env:FRONTEND_PORT = '15189'
$proyecto = 'rumbo-t21-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumbo = @('compose', '-p', $proyecto, '-f', 'compose.yaml')
docker @rumbo up -d --build --wait db backend frontend
docker @rumbo exec -T backend alembic current
docker @rumbo exec -T backend pytest -ra -W error tests/test_repositorio.py tests/test_envio.py
docker @rumbo exec -T backend pytest -ra -W error
$python = @('app/main.py', 'app/modulos/repositorio.py', 'app/modulos/bandeja/envio.py', 'tests/test_repositorio.py')
docker @rumbo exec -T backend ruff check @python
docker @rumbo exec -T backend ruff format --check @python
docker @rumbo exec -T frontend npm run tipos
docker @rumbo exec -T frontend npm run build
git diff --check
```

## Recorrido con cuentas ficticias

```powershell
docker @rumbo exec -T backend python scripts/crear_usuarios_prueba.py
docker @rumbo exec -T backend python scripts/probar_t18.py preparar
```

1. Entra como operador en [P07](http://127.0.0.1:15189/repositorio). Crea un borrador de ficha de carrera con sede, carrera y atajo. Comprueba que puedes editarlo y que solo la administradora puede publicarlo.
2. Desde una sesión de administradora, publica el borrador y prueba la búsqueda por título, sede, carrera y atajo. Intenta publicar otro artículo con el mismo atajo. Una promoción requiere fin de vigencia. Los campos de vigencia usan la hora de Bolivia.
3. En [P02](http://127.0.0.1:15189/bandeja) abre una conversación asignada con ventana vigente. Pulsa `/` al inicio de una línea del compositor, busca el atajo y elige **Insertar**. Comprueba que puedes añadir texto al artículo o quitarlo. Los borradores, artículos futuros y vencidos quedan fuera de este selector.
4. La suite usa Meta simulada para completar el envío. Comprueba el vínculo a la versión del contenido y la transición **Calificado → Informado** del lead vigente al enviar una ficha de carrera o promoción. Un envío fallido conserva la etapa. Enviar de nuevo registra el uso en el nuevo mensaje y conserva una sola transición.

P07 usa las tablas existentes de artículos. El contenido enviado queda vinculado a su versión en el mensaje. La demo permite editar el artículo actual y mantiene esa referencia histórica, sin una pantalla de gestión de versiones.

Si la conversación conserva un lead de un periodo anterior, el envío efectivo de un artículo atribuye al autor al lead vigente. La atribución y el cambio a **Informado**, cuando corresponde, se guardan en la misma transacción. El envío fallido conserva la etapa y la atribución de ambos leads.

## Resultado en el worktree

La suite completa de backend pasó **279 pruebas** en PostgreSQL y Docker. También pasaron las 17 pruebas focalizadas de artículos y envío, Ruff, la comprobación de formato, los tipos de TypeScript y la compilación del frontend. Alembic quedó en `t23_precision_jornada (head)`.

Con la corrección de atribución de B-01 pasaron **281 pruebas de backend** y **19 focalizadas** en Docker. Las regresiones cubren ficha de carrera, promoción y guion en conversaciones vinculadas a un lead antiguo. También pasaron Ruff y la comprobación de formato en los dos archivos Python de la corrección.

En el navegador, una administradora ficticia creó y publicó un borrador en P07. Un operador ficticio abrió el selector con `/` en P02, encontró el artículo por su atajo e insertó su contenido en la respuesta. Las pruebas automatizadas verificaron la transición y el historial usando Meta simulada.

## Detener el proyecto

```powershell
docker @rumbo down
```
