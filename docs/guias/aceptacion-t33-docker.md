# Validar Tomar, Transferir y Cerrar en Docker

Ejecuta los comandos desde el worktree de T-33, en una misma ventana de PowerShell con Docker Desktop abierto. El proyecto usa PostgreSQL y volúmenes propios. Los servicios se publican en `127.0.0.1`, en los puertos 15473, 18073 y 15173. Las cuentas, los contactos y las conversaciones son ficticios.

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
$env:DB_PORT = '15473'
$env:BACKEND_PORT = '18073'
$env:FRONTEND_PORT = '15173'
$rumboT33Proyecto = 'rumbo-t33-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboT33Compose = @('compose', '-p', $rumboT33Proyecto, '-f', 'compose.yaml')
docker @rumboT33Compose up -d --build --wait --wait-timeout 135 db backend frontend
if ($LASTEXITCODE -ne 0) { throw 'Docker no pudo iniciar T-33.' }
docker @rumboT33Compose exec -T backend alembic current
```

En el entorno `pruebas`, el temporizador periódico está desactivado para que el escenario de dos sesiones sea estable. Las pruebas de vencimiento y reparto ejecutan las operaciones correspondientes contra PostgreSQL. La instancia se inicia con las variables de Meta vacías.

## Ejecutar las pruebas

Ejecuta las pruebas con la base de conversaciones vacía, antes de preparar el escenario manual.

```powershell
docker @rumboT33Compose exec -T backend pytest -ra -W error tests/test_acciones_bandeja.py tests/test_tiempo_real.py
docker @rumboT33Compose exec -T backend pytest -ra -W error
$rumboT33Python = @(
    'app/main.py',
    'app/modulos/bandeja/acciones.py',
    'app/modulos/bandeja/asignacion.py',
    'app/modulos/bandeja/avisos.py',
    'app/modulos/bandeja/consulta.py',
    'app/modulos/bandeja/permisos.py',
    'app/modulos/bandeja/temporizadores.py',
    'tests/test_acciones_bandeja.py',
    'tests/test_tiempo_real.py'
)
docker @rumboT33Compose exec -T backend ruff check @rumboT33Python
docker @rumboT33Compose exec -T backend ruff format --check @rumboT33Python
docker @rumboT33Compose exec -T frontend npm run tipos
docker @rumboT33Compose exec -T frontend npm run build
git diff --check
```

Las pruebas focalizadas incluyen dos tomas simultáneas tanto de operadores como de administradoras. El servidor compara la revisión del chat bajo el candado de reparto. La segunda solicitud recibe un conflicto y la bandeja vuelve a consultar el estado. Una prueba con dos WebSockets mantiene abierta la transacción de transferencia, comprueba el silencio durante la transacción y después de revertirla, y verifica la transferencia confirmada, las invalidaciones de cola y el aviso de cierre.

## Preparar dos sesiones

```powershell
docker @rumboT33Compose exec -T backend python scripts/crear_usuarios_prueba.py
docker @rumboT33Compose exec -T backend python scripts/probar_t18.py preparar

@'
BEGIN;
SET LOCAL search_path TO crm, public;
UPDATE usuario SET tope_conversaciones = 1
WHERE email IN ('funcionario1@rumbo.test', 'funcionario2@rumbo.test');
WITH persona AS (
    INSERT INTO contacto (nombre) VALUES ('Contacto ficticio de cupo T-33') RETURNING id
)
INSERT INTO conversacion (contacto_id, linea_id, operador_id, estado, asignada_en, primera_respuesta_vence_en)
SELECT persona.id, linea.id, usuario.id, 'asignada', now(), now() + interval '1 hour'
FROM persona
CROSS JOIN linea
CROSS JOIN usuario
WHERE linea.es_prueba AND linea.nombre = 'WhatsApp ficticio T-18'
  AND usuario.email = 'funcionario2@rumbo.test';
COMMIT;
'@ | docker @rumboT33Compose exec -T db psql -U postgres -d crm -v ON_ERROR_STOP=1
```

Abre [P02 en el puerto de prueba](http://127.0.0.1:15173/bandeja) en dos perfiles privados independientes, por ejemplo un navegador Firefox y un navegador Edge. Inicia sesión como `funcionario1@rumbo.test` y `funcionario2@rumbo.test` con la contraseña que mostró el script. Espera a ver **En vivo** en ambas ventanas.

1. En ambas sesiones abre **Cola** y selecciona **Contacto ficticio en cola**. Comprueba que **Transferir** y **Cerrar** explican por qué están deshabilitados. Abre **Tomar** en ambas y confirma en paralelo. Debe quedar un único operador asignado, aunque ya esté al tope. La segunda sesión debe mostrar el conflicto o que la conversación dejó de estar disponible si recibió primero el aviso. Su fila de cola desaparece sin recargar.
2. En la sesión ganadora, abre **Transferir**, selecciona al otro funcionario y escribe `Seguimiento ficticio T-33`. Verifica el aviso de tope, confirma y comprueba que la fila sale de la bandeja de origen. En la de destino debe aparecer en **Me deben respuesta**. Al abrirla, la nota interna muestra el autor, el motivo y la hora.
3. En destino, selecciona **Transferir** y **Devolver a la cola**. Comprueba que ambas sesiones vuelven a ver la fila en **Cola**. Tómala desde cualquiera de ellas. La nota vuelve a estar visible cuando el nuevo operador queda asignado.
4. Selecciona **Cerrar**, elige **No aplica** y confirma. Comprueba que el chat sale de la bandeja activa sin recargar. En la sesión de Funcionario 1, abre **Prospecto ficticio T-18** y elige el motivo **Resuelta**. El diálogo debe informar los datos de interés que faltan y abrir la ficha desde **Ver ficha**.
5. En una de las sesiones entra como `administradora1@rumbo.test`. Abre P02 desde el menú y entra en **Otras asignadas**. Verifica que puedes gestionar una conversación ajena y que el compositor permanece reservado al operador asignado.

## Detener el proyecto

```powershell
docker @rumboT33Compose down
```

Para repetir con una base vacía, inicia un proyecto con un nombre nuevo siguiendo el primer paso.
