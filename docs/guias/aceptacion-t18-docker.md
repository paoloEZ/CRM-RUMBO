# Validar la bandeja de T-18 en Docker

Usa PowerShell en el worktree `CRM-RUMBO-T18` y conserva la misma ventana durante todos los pasos. El proyecto genera un volumen nuevo y usa los puertos locales 15462, 18062 y 15162. Trabaja con los valores de `.env.example` y sin conexión a Meta.

## 1. Levantar la instancia de prueba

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
$env:DB_PORT = '15462'
$env:BACKEND_PORT = '18062'
$env:FRONTEND_PORT = '15162'
$rumboT18Proyecto = 'rumbo-t18-manual-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboT18Compose = @('compose', '-p', $rumboT18Proyecto, '-f', 'compose.yaml')
docker @rumboT18Compose up -d --build --wait --wait-timeout 135 db backend frontend
if ($LASTEXITCODE -ne 0) { throw 'Docker no pudo iniciar T-18.' }
```

## 2. Ejecutar las pruebas

Ejecuta las pruebas antes de cargar el escenario manual para conservar la base de pruebas vacía de conversaciones.

```powershell
docker @rumboT18Compose exec -T backend pytest -vv -W error tests/test_chat_bandeja.py tests/test_tiempo_real.py
docker @rumboT18Compose exec -T backend pytest -ra -W error
docker @rumboT18Compose exec -T frontend npm run tipos
docker @rumboT18Compose exec -T frontend npm run build
```

El primer comando cubre 12 pruebas, incluida la carga desde el compositor de una imagen a través de la API. Verifica con Meta simulada que la API envía el adjunto, lo guarda y publica los avisos correspondientes al operador. Los estados y ecos se guardan en PostgreSQL real. Otra prueba deja vencer un WebSocket y verifica el 401, un nuevo socket con cookie válida y la lectura de lo persistido durante la desconexión.

## 3. Comprobar la interfaz

Carga los datos ficticios. Luego abre `http://127.0.0.1:15162/bandeja` en una ventana privada para usar una sesión separada de otros proyectos locales.

```powershell
docker @rumboT18Compose exec -T backend python scripts/crear_usuarios_prueba.py
docker @rumboT18Compose exec -T backend python scripts/probar_t18.py preparar
```

1. Entra con `funcionario1@rumbo.test` y la contraseña que imprime el primer comando. Usa esa contraseña solo en el proyecto aislado.
2. En **Me deben respuesta**, busca `Consulta ficticia T-18`. En los filtros selecciona **WhatsApp ficticio T-18** y **Nuevo**. Cambia la etapa a **Calificado** para ver el resultado vacío y luego vuelve a **Todas**.
3. Abre **Prospecto ficticio T-18**. Comprueba la línea, el operador, el plazo y la ficha con la etapa. Pliégala y ábrela. En **Conversaciones anteriores**, abre la conversación **Resuelta** y comprueba que el historial es de solo lectura. Vuelve al chat actual.
4. Escribe un borrador y comprueba que **Adjuntar imagen** acepta PNG o JPEG. Si pulsas **Enviar**, esta instancia presenta el mensaje de línea sin credenciales. El envío aceptado de texto e imagen con el número autorizado puede validarse en una instancia de Meta siguiendo la [guía de T-13](envio-whatsapp.md).
5. En **Cola**, abre **Contacto ficticio en cola** y verifica que puedes leerlo y que el compositor está deshabilitado. Vuelve al chat de **Prospecto ficticio T-18** antes del siguiente paso.

## 4. Comprobar eco, entrega y reconexión

Con el chat del prospecto abierto, ejecuta el eco. Debe aparecer **Respondido desde WhatsApp Business** sin recargar. El prospecto pasa a **Esperando al prospecto** y el chat sigue abierto.

```powershell
docker @rumboT18Compose exec -T backend python scripts/probar_t18.py eco
```

Detén el backend y espera a ver **Conectando avisos…**. Aplica la entrega en un contenedor temporal con el mismo PostgreSQL de prueba e inicia de nuevo el backend. Al volver a **En vivo** debe verse **Entregado** en el mismo chat. Si quieres comprobar el cierre por sesión inválida, sal desde la barra de la aplicación y verifica que el chat desaparece. Las pruebas automáticas del paso 2 reproducen también el vencimiento del propio socket.

```powershell
docker @rumboT18Compose stop backend
# Espera a ver «Conectando avisos…» antes de ejecutar estas dos líneas.
docker @rumboT18Compose run --rm --no-deps backend python scripts/probar_t18.py entrega
docker @rumboT18Compose up -d --wait backend
```

## 5. Detener la instancia

```powershell
docker @rumboT18Compose down
```

El volumen queda disponible. Para repetir desde cero, inicia un proyecto nuevo con el bloque del paso 1.


## Evidencia de la rama

- Docker Desktop, proyecto y volumen nuevos, sobre `48cfedf` de `main` con T-34 y T-10. Alembic informó `0002 (head)` y la suite completa obtuvo **213 pruebas aprobadas** con `-W error`. Ruff pasó sobre los archivos tocados. También pasaron la revisión de tipos y la compilación del frontend.
- Chrome con datos ficticios mostró las pestañas, filtros, tres columnas en escritorio, ficha plegable, historial de solo lectura y eco sin recargar. También se comprobó el estado de entrega al reconectar y la salida al ingreso al invalidar la cookie.
- El escenario local usa PostgreSQL real y eventos ficticios. La aceptación real previa de WhatsApp corresponde al [envío de T-13](envio-whatsapp.md#resultado-de-la-prueba-real). La ejecución de T-18 usó Meta simulada para verificar el envío de la imagen desde el nuevo compositor.

## Validación manual de Paolo en Docker

Confirmó que funcionaron las pestañas, los filtros y la ficha. Al reconectar, el eco apareció como **Entregado** en el mismo chat sin recargar la página.
