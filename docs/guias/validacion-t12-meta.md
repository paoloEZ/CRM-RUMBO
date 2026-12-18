# T-12 · Validación de un mensaje real de prueba

**Estado al 18 de diciembre de 2026: aprobada.** El especialista confirmó dos envíos de `hello_world` desde el número de prueba (panel de Meta y script del CRM), la verificación del callback, la suscripción `messages`, la asociación de la aplicación con la WABA y la recepción de un evento de ejemplo con firma válida. La [aceptación automatizada](aceptacion-t12-docker.md) comprobó la persistencia y la deduplicación con eventos ficticios.

## Resultado de la prueba real

Paolo ejecutó la prueba el 18 de diciembre de 2026 sobre `becb91b`, en el proyecto Docker aislado del PR #18. El callback se verificó y el backend recibió, con firma válida, un mensaje de WhatsApp desde el remitente autorizado. Registró `entrante_guardado: 1` y `conversaciones_nuevas: 1`. La consulta agregada sobre PostgreSQL devolvió `0` antes de enviar el mensaje y `1` después. Se conserva únicamente este resultado agregado.

## Repetir la prueba en un entorno aislado

1. Usar un worktree de la rama en revisión y un dispositivo autorizado cuyo número y perfil estén aprobados para una prueba privada. Usar solo la aplicación, la WABA y la línea de prueba. El CRM guarda la identidad que Meta entrega, así que el volumen de esta prueba debe mantenerse local y separado, fuera de respaldos y artefactos que se compartan.
2. En ese worktree, copiar `.env.example` a `.env.t12-meta` y configurar los cuatro valores de Meta en privado. Conservar el archivo fuera del control de versiones y elegir dos puertos locales libres. En el panel, confirmar en **Configuración básica → Paso 1. Probar** que el dispositivo está autorizado. En **Paso 2. Configuración de producción → Configurar webhooks**, comprobar el callback y el campo `messages`. El identificador del número se usa para registrar la línea. El de la WABA se usa para comprobar que la aplicación aparece en `GET /<WABA_ID>/subscribed_apps`. Ver [guía de conexión](conectar-whatsapp.md).
3. Iniciar el proyecto separado desde PowerShell. Si se reutiliza la misma app de prueba, guardar en privado el callback anterior para poder restaurarlo al terminar.

```powershell
if (-not (Test-Path -LiteralPath .env.t12-meta)) {
    Copy-Item -LiteralPath .env.example -Destination .env.t12-meta -ErrorAction Stop
}
git check-ignore .env.t12-meta
notepad .env.t12-meta
```

En una sesión sin variables de Meta exportadas, desde el mismo worktree:

```powershell
$env:DB_PORT = '15443'
$env:BACKEND_PORT = '18043'
$rumboMetaProyecto = 'rumbo-t12-meta-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$rumboMetaCompose = @('compose', '-p', $rumboMetaProyecto, '--env-file', '.env.t12-meta', '-f', 'compose.yaml')
docker @rumboMetaCompose up -d --build --wait db backend
docker @rumboMetaCompose exec -T backend python scripts/registrar_linea.py --sede Cochabamba --prueba
docker @rumboMetaCompose --profile tunel up -d tunel
docker @rumboMetaCompose logs --tail 40 tunel
```

Configurar la URL pública del túnel con `/webhooks/meta` en el panel de Meta, verificar el callback y confirmar la suscripción. Con el túnel activo, la siguiente consulta devuelve solo un conteo:

```powershell
$rumboConsultaT12 = @'
SELECT count(*) AS entrantes_persistidos
FROM crm.mensaje m
JOIN crm.conversacion c ON c.id = m.conversacion_id
JOIN crm.linea l ON l.id = c.linea_id
WHERE l.activa AND l.es_prueba
  AND l.nombre = 'WhatsApp Cochabamba (prueba)'
  AND m.direccion = 'entrante'
  AND m.externo_id IS NOT NULL
  AND m.texto = 'RUMBO T12 validacion institucional';
'@
docker @rumboMetaCompose exec -T db psql -U postgres -d crm -v ON_ERROR_STOP=1 -c $rumboConsultaT12
```

Confirmar que el conteo inicial sea `0`. Enviar una sola vez el texto ficticio `RUMBO T12 validacion institucional` al número de prueba desde WhatsApp en el dispositivo autorizado. Repetir la consulta y comprobar que devuelve `1`. El registro del backend debe indicar `entrante_guardado` en el evento correspondiente:

```powershell
docker @rumboMetaCompose logs --since 5m backend | Select-String -Pattern 'entrante_guardado'
docker @rumboMetaCompose exec -T db psql -U postgres -d crm -v ON_ERROR_STOP=1 -c $rumboConsultaT12
docker @rumboMetaCompose --profile tunel stop tunel backend db
```

Restaurar el callback anterior si se cambió. Registrar en el PR solamente el SHA probado, la fecha, el resultado del webhook y los conteos. La evidencia queda completa cuando se observa un evento firmado y el incremento de `0` a `1`. El reenvío manual desde WhatsApp genera otro mensaje. La garantía de deduplicación se cubre con la prueba automatizada que repite el mismo evento.
