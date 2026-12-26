# Validar la disponibilidad de operadores en Docker

Ejecuta los comandos en PowerShell desde el worktree de T-19. Docker Desktop usa un proyecto con base y volúmenes propios. Los puertos del ejemplo son 15479, 18079 y 15179. Las pruebas usan datos ficticios y Meta queda sin credenciales.

## Levantar el proyecto

```powershell
foreach ($rumboLinea in Get-Content -LiteralPath '.env.example') {
    if ($rumboLinea -match '^([A-Z_][A-Z_0-9]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}
foreach ($rumboNombre in @('COMPOSE_PROFILES', 'COMPOSE_ENV_FILES', 'META_API_VERSION')) {
    [Environment]::SetEnvironmentVariable($rumboNombre, $null, 'Process')
}
$env:COMPOSE_DISABLE_ENV_FILE = '1'
$env:ENTORNO = 'pruebas'
$env:DB_PORT = '15479'
$env:BACKEND_PORT = '18079'
$env:FRONTEND_PORT = '15179'
$rumboT19Proyecto = 'rumbo-t19-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboT19Compose = @('compose', '-p', $rumboT19Proyecto, '-f', 'compose.yaml')
docker @rumboT19Compose up -d --build --wait --wait-timeout 135 db backend frontend
if ($LASTEXITCODE -ne 0) { throw 'Docker no pudo iniciar T-19.' }
```

## Pruebas automatizadas

Ejecuta las pruebas antes de poblar la bandeja para el ensayo.

```powershell
docker @rumboT19Compose exec -T backend alembic current
$rumboT19Pruebas = @(
    'tests/test_disponibilidad.py',
    'tests/test_recepcion.py',
    'tests/test_asignacion.py',
    'tests/test_autenticacion.py',
    'tests/test_tiempo_real.py',
    'tests/test_acciones_bandeja.py',
    'tests/test_ficha_lead.py',
    'tests/test_integracion_t19_t20.py'
)
docker @rumboT19Compose exec -T backend pytest -ra -W error @rumboT19Pruebas
docker @rumboT19Compose exec -T backend pytest -ra -W error
$rumboT19Python = @(
    'app/main.py',
    'app/modulos/bandeja/asignacion.py',
    'app/modulos/bandeja/avisos.py',
    'app/modulos/bandeja/disponibilidad.py',
    'app/modulos/bandeja/recepcion.py',
    'app/nucleo/autenticacion.py',
    'tests/test_disponibilidad.py',
    'tests/test_integracion_t19_t20.py',
    'tests/test_recepcion.py',
    'tests/test_tiempo_real.py'
)
docker @rumboT19Compose exec -T backend ruff check @rumboT19Python
docker @rumboT19Compose exec -T backend ruff format --check @rumboT19Python
docker @rumboT19Compose exec -T frontend npm run tipos
docker @rumboT19Compose exec -T frontend npm run build
git diff --check
```

La señal del navegador mantiene la elegibilidad para el reparto durante el intervalo de RN-01. Si deja de llegar, el operador pierde elegibilidad al cabo de dos minutos y conserva sus conversaciones y su estado explícito. La señal usa la sesión vigente sin renovar la cookie.

## Ensayo en navegador

Carga usuarios y conversaciones ficticias. El escenario habilita el horario completo en la base aislada para comprobar el reparto a cualquier hora.

```powershell
docker @rumboT19Compose exec -T backend python scripts/crear_usuarios_prueba.py
docker @rumboT19Compose exec -T backend python scripts/probar_t18.py preparar
@'
BEGIN;
SET LOCAL search_path TO crm, public;
DELETE FROM horario_atencion;
DELETE FROM feriado;
INSERT INTO horario_atencion (dia_semana, hora_inicio, hora_fin)
SELECT dia, '00:00'::time, '24:00'::time FROM generate_series(1, 7) dia;
COMMIT;
'@ | docker @rumboT19Compose exec -T db psql -U postgres -d crm -v ON_ERROR_STOP=1
```

1. Abre [P02 en el puerto de prueba](http://127.0.0.1:15179/bandeja) en dos perfiles privados independientes. Entra con `funcionario1@rumbo.test` y `funcionario2@rumbo.test` con la contraseña ficticia que mostró el script. Espera a ver **En vivo**.
2. Con Funcionario 2 elige **Disponible** en la barra. La conversación **Contacto ficticio en cola** debe salir de la cola y aparecer en **Me deben respuesta** en su sesión. La cola de Funcionario 1 también se actualiza.
3. Cambia Funcionario 2 a **En pausa** y comprueba que conserva esa conversación. Recarga su sesión y verifica que el selector sigue en **En pausa**.
4. Cambia Funcionario 2 a **Desconectado**. Comprueba que pierde la conversación pendiente, que la fila vuelve a **Cola** en ambas sesiones y que Funcionario 1 la recibe al pasar a **Disponible**.
5. En la sesión de Funcionario 2 selecciona **Disponible**. En la sesión de Funcionario 1 abre **Prospecto ficticio T-18**. Ejecuta el eco y comprueba que la conversación pasa a **Esperando al prospecto**. Al elegir **Desconectado**, debe seguir en esa pestaña a nombre de Funcionario 1.

```powershell
docker @rumboT19Compose exec -T backend python scripts/probar_t18.py eco
```

En esta instancia, `ENTORNO=pruebas` deja desactivado el temporizador periódico. El paso 4 muestra la vuelta a cola antes de que un operador se ponga disponible. Las pruebas automatizadas cubren también la respuesta posterior del prospecto y el comportamiento fuera del horario.

## Resultado en el worktree

En Docker Desktop pasaron las 232 pruebas del backend y las 57 de la ejecución focalizada. Alembic quedó en `0002 (head)`. Pasaron Ruff y la comprobación de formato en los archivos Python modificados, la comprobación de tipos y la compilación del frontend. Ruff global informó 13 incidencias preexistentes en otros archivos.

En dos sesiones ficticias de navegador se comprobó que **Disponible** toma la siguiente conversación de la cola, **En pausa** conserva la conversación incluso al recargar y **Desconectado** devuelve las pendientes a cola mientras conserva las que esperan al prospecto. La otra bandeja reflejó los cambios de cola sin recargar.

La regresión conjunta vuelve a probar la asignación con T-20 integrada. La recepción vincula el lead vigente antes del reparto en una conversación nueva y al recibir una respuesta de un prospecto cuyo operador se desconectó. El segundo caso parte de una conversación vinculada a un lead histórico de otra sede. También se comprueba la deduplicación del mensaje y del historial tras el reparto.

Sobre `main` en `b1ac230672499b7c9d4e447fbe5dc0d8daa49ec5`, pasaron las **245 pruebas de backend** y las **76 focalizadas** en Docker con PostgreSQL. Alembic quedó en `0002 (head)`. Pasaron Ruff y formato en los diez archivos Python de la rama, la comprobación de tipos y la compilación del frontend.

## Detener el proyecto

```powershell
docker @rumboT19Compose down
```
