# Validar la ficha y las etapas de P02 en Docker

Usa PowerShell desde el worktree de T-20. El proyecto de Docker Desktop crea su propia base y sus propios volúmenes. Los puertos se publican en la interfaz local y las variables de Meta quedan vacías.

## Arranque y pruebas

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
$env:DB_PORT = '15480'
$env:BACKEND_PORT = '18080'
$env:FRONTEND_PORT = '15180'
$rumboT20Proyecto = 'rumbo-t20-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboT20Compose = @('compose', '-p', $rumboT20Proyecto, '-f', 'compose.yaml')
docker @rumboT20Compose up -d --build --wait --wait-timeout 135 db backend frontend
if ($LASTEXITCODE -ne 0) { throw 'Docker no pudo iniciar T-20.' }
docker @rumboT20Compose exec -T backend alembic current
docker @rumboT20Compose exec -T backend pytest -ra -W error tests/test_ficha_lead.py tests/test_chat_bandeja.py tests/test_acciones_bandeja.py tests/test_recepcion.py
docker @rumboT20Compose exec -T backend pytest -ra -W error
$rumboT20Python = @(
    'app/main.py',
    'app/modulos/bandeja/acciones.py',
    'app/modulos/bandeja/consulta.py',
    'app/modulos/bandeja/envio.py',
    'app/modulos/bandeja/ficha.py',
    'app/modulos/bandeja/permisos.py',
    'app/modulos/bandeja/recepcion.py',
    'app/modulos/leads/__init__.py',
    'app/modulos/leads/etapas.py',
    'tests/test_acciones_bandeja.py',
    'tests/test_ficha_lead.py'
)
docker @rumboT20Compose exec -T backend ruff check @rumboT20Python
docker @rumboT20Compose exec -T backend ruff format --check @rumboT20Python
docker @rumboT20Compose exec -T frontend npm run tipos
docker @rumboT20Compose exec -T frontend npm run build
git diff --check
```

## Ensayo con datos ficticios

Carga las cuentas y el escenario al terminar las pruebas.

```powershell
docker @rumboT20Compose exec -T backend python scripts/crear_usuarios_prueba.py
docker @rumboT20Compose exec -T backend python scripts/probar_t18.py preparar
```

1. Entra en [P02 de prueba](http://127.0.0.1:15180/bandeja) como `funcionario1@rumbo.test`. Abre **Prospecto ficticio T-18** y selecciona **Editar ficha**.
2. Registra una edad declarada de 17 años y el sexo. Selecciona una sede y una carrera del catálogo, escribe un nombre ficticio para el tutor, elige el parentesco y deja el celular vacío. Marca **Intención de inscribirse** y guarda.
3. Comprueba la ficha completa, la marca de menor, el tutor, la intención y el avance a **Calificado** en el historial. Vuelve a editar para marcar **Informado**, pasar a seguimiento y luego marcar **Perdido** con un motivo. Verifica autor, origen y fecha de los cambios.
4. Cierra como **Resuelta** y comprueba que la conversación sale de la bandeja activa. En una conversación que otro usuario puede leer desde cola, la edición corresponde a la administradora o al operador cuando quede asignada a su nombre.

Las pruebas automatizadas simulan un mensaje posterior para verificar que un lead perdido vuelve a seguimiento dentro del mismo periodo. Para el cierre RN-14, la ficha y la acción **Resuelta** consultan el mismo lead del periodo vigente. Si tiene sede y carrera, el cierre vincula ese lead a la conversación en la misma transacción. El cierre directo funciona aunque la conversación estuviera vinculada a un periodo anterior o aún no tuviera un lead vinculado. Si falta el lead vigente o su sede o carrera, el cierre se rechaza y se conserva el vínculo previo. Las pruebas verifican además que el lead histórico conserva sus datos.

Al llegar un mensaje del periodo vigente, la recepción actualiza el vínculo de la conversación si ya existe un lead de ese periodo. Un mensaje atrasado conserva el vínculo existente. La reactivación de etapa sigue usando la fecha del mensaje.

## Resultado en el worktree

Pasaron las 228 pruebas del backend con PostgreSQL en Docker Desktop aislado. Alembic quedó en `0002 (head)`. Pasaron Ruff y la comprobación de formato en los archivos Python modificados, la comprobación de tipos, la compilación del frontend y `git diff --check`. Ruff global informó 19 incidencias preexistentes en otros archivos.

En el navegador se verificaron la edición de sede y carrera, el tutor de un menor, la marca de intención, la calificación automática, el cambio a **Perdido** con motivo y el historial con autor. Después de completar la ficha, **Resuelta** retiró la conversación de la bandeja activa.

Tras corregir el cierre directo y la recepción al cambiar de periodo, pasaron las 233 pruebas del backend en Docker. Las cinco regresiones nuevas cubren ambos comportamientos. También pasaron las 40 pruebas focalizadas, Alembic en `0002 (head)`, Ruff en los seis archivos Python de la corrección, los tipos de TypeScript y la compilación del frontend.

## Contrato para el cruce de inscritos

El módulo `app.modulos.leads.etapas` permite que T-11 confirme la etapa dentro de la misma transacción que persiste el cruce. Después de guardar o actualizar el inscrito con su `contacto_id`, `periodo_id` y `estado_cruce` automático o manual, el importador puede llamar a:

```python
cambiar_etapa(
    sesion,
    lead_id,
    "inscrito",
    "sistema",
    inscrito_id=inscrito_id,
    usuario_id=usuario_id,
)
```

La función verifica que el cruce corresponda al mismo contacto y periodo. Guarda el vínculo y el historial, conserva `operador_ultimo_id` y devuelve `False` si el mismo inscrito ya estaba enlazado. El importador conserva el control del commit. El cambio se realiza sobre las tablas existentes.

La ficha ofrece la acción manual **Marcar como informado** de RN-21. La aplicación de ese evento por artículo se conecta en T-21 y la transición por derivación de inscripción se conecta en T-22. T-16 ya registra **En espera** por inactividad.

## Detener el proyecto

```powershell
docker @rumboT20Compose down
```
