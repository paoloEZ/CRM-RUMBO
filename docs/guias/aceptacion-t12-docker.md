# T-12 · Evidencia automatizada de integración

T-07 está en `main` por el squash [97b2cac](https://github.com/paoloEZ/CRM-RUMBO/commit/97b2cac9257d6af5bb054c74cf035a582381c253) del [PR #14](https://github.com/paoloEZ/CRM-RUMBO/pull/14). El [PR #16](https://github.com/paoloEZ/CRM-RUMBO/pull/16) conserva la rama apilada. Se aplicó únicamente [bfbe7eb](https://github.com/paoloEZ/CRM-RUMBO/commit/bfbe7eb97f0152e1e47cccda714a178f768c0626) sobre `origin/main`, mediante `git cherry-pick -x`. Aplicó sin conflictos. El diff conserva los cambios compartidos de T-12 en el webhook, pruebas y guía. La composición Docker, el script de envío de prueba y la migración inicial conservan sus versiones de `main`.

## Ejecuciones registradas

| Código probado | Comprobación | Resultado |
|---|---|---|
| `bfbe7eb` en la rama apilada | Suite Docker, según transferencia de Meta | 129 aprobadas, 0 fallos, 1 advertencia |
| `bfbe7eb` en la rama apilada | Guardado por webhook y dos entregas del mismo identificador, con eventos ficticios y PostgreSQL real | 2 aprobadas, con reversión de las transacciones |
| `8ed7915` sobre `97b2cac` | `pytest -ra` en Docker, PostgreSQL 16 + pgvector, rol de aplicación | **129 aprobadas, 0 fallos, 0 omitidas, 1 advertencia**, 9,02 s |
| `8ed7915` sobre `97b2cac` | Carga de esquema y seis grupos de pruebas SQL | **6 grupos aprobados**, con los rechazos esperados (11, 3, 7, 3, 0 y 0) |
| `8ed7915` sobre `97b2cac` | `npm run build` en Docker, incluye `tsc --noEmit` | Compilación correcta |

La advertencia es de Starlette por el uso de `httpx` en `TestClient`. Quedó registrada para el seguimiento de dependencias. El proyecto usado fue `rumbo-t12-aceptacion-cb65e424`, con volumen nuevo `rumbo-t12-aceptacion-cb65e424_pgdata`, configuración ficticia y puertos locales 15442 y 18042. La compilación web se ejecutó como contenedor de un solo uso sin publicar su puerto. El entorno original y su base quedaron fuera de esta ejecución.

Ruff registró 7 avisos de estilo preexistentes en las dos pruebas modificadas (`test_autenticacion.py` y `test_meta.py`). Los mismos archivos en `main` registraron 9 avisos. El formateador marcó líneas de `test_meta.py` que ya venían de T-07. La consulta agregada de la guía real se ejecutó sobre la base sintética y devolvió `0`, como se espera antes de enviar el mensaje.

La [validación con un mensaje real de Meta](validacion-t12-meta.md) se aprobó por separado.

## Seguimiento de mantenimiento

El 18 de diciembre de 2026 se repitió la suite del backend en Docker con PostgreSQL aislado tras añadir `httpx2` al entorno de pruebas y corregir el cierre de las conexiones del fixture. `pytest -ra -W error` dio **129 aprobadas, 0 fallos y 0 omitidas**. `pip check`, `ruff check` y `ruff format --check` también pasaron en el entorno de mantenimiento. Las verificaciones de Ruff se limitaron a los cinco archivos de pruebas modificados.

## Repetir en Windows

Desde la raíz del worktree del PR, abrir una sesión nueva de PowerShell 7. El bloque carga los valores ficticios versionados en `.env.example` en ese proceso, crea un proyecto Compose con nombre único y conserva su volumen. Si un puerto local está ocupado, ajustar el valor correspondiente en el bloque.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

foreach ($rumboLinea in Get-Content -LiteralPath .env.example) {
    if ($rumboLinea -match '^([A-Z][A-Z_0-9]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
$env:DB_PORT = '15442'
$env:BACKEND_PORT = '18042'
$env:FRONTEND_PORT = '15142'
$env:N8N_PORT = '15642'
$env:METABASE_PORT = '13042'
$env:META_API_VERSION = 'v25.0'
$env:LOG_FORMATO = 'json'
$env:LOG_NIVEL = 'INFO'
$env:COMPOSE_PROFILES = ''
$env:COMPOSE_ENV_FILES = ''
$env:COMPOSE_DISABLE_ENV_FILE = '1'

$rumboProyecto = 'rumbo-t12-aceptacion-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboCompose = @('compose', '-p', $rumboProyecto, '--env-file', '.env.example', '-f', 'compose.yaml')
Write-Output "Proyecto aislado $rumboProyecto"
try {
    docker @rumboCompose up -d --build --wait --wait-timeout 120 db backend
    docker @rumboCompose ps
    docker @rumboCompose exec -T -e ENTORNO=pruebas backend pytest -ra
    docker @rumboCompose exec -T db bash /esquema/pruebas/correr.sh crm_pruebas_t12
    docker @rumboCompose run --rm --no-deps --build frontend npm run build
}
finally {
    docker @rumboCompose stop backend db
}
```
