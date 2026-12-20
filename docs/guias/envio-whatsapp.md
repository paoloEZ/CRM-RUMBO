# T-13 · Responder por WhatsApp desde RUMBO CRM

La API local expone `POST /bandeja/conversaciones/{id}/mensajes`. Requiere una sesión de operador o administradora y que la conversación esté asignada a ese usuario. El backend solo llama a Meta cuando la línea está activa y el último mensaje entrante tiene menos de 24 horas (RN-16). Responde al BSUID del último mensaje si está disponible. En las líneas registradas con `--prueba`, prioriza el teléfono incluido en el último mensaje para identificar al destinatario ante la lista de pruebas de Meta. Para los registros anteriores usa el teléfono del mensaje o de su contacto. [Identificadores de WhatsApp](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-scoped-user-ids/).

Estos cuerpos de ejemplo usan datos ficticios.

```json
{"tipo":"texto","texto":"Respuesta de prueba"}
```

```json
{"tipo":"imagen","imagen_meta_id":"100000000000099","texto":"Imagen de prueba"}
```

Para enviar una imagen alojada en un servidor público se puede indicar `imagen_url` en lugar de `imagen_meta_id`. Usar una URL HTTPS de un archivo de prueba autorizado. El CRM guarda la referencia del envío y el pie de foto. La carga del archivo desde el compositor y el almacenamiento propio quedan para su implementación en la bandeja. [Imágenes en WhatsApp Cloud API](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/image-messages/).

La respuesta local `201` incluye el ID interno y el estado del mensaje creado. `enviado` indica que Meta devolvió un identificador. Si lo rechaza, queda `fallido` con el código de error cuando está disponible. Si la respuesta de Meta es incierta, queda `pendiente`. Antes de repetir un envío incierto, comprobar el chat en el dispositivo autorizado. Los estados del webhook actualizan los mensajes de esa línea y pueden llegar fuera de orden.

Si aparece `131030`, verifica en **Configuración de la API** de Meta que el celular figure como destinatario autorizado del número de prueba seleccionado.

## Procedimiento de prueba real

Desde el worktree de T-13, prepara un proyecto y volumen nuevos con los pasos de [validación real de T-12](validacion-t12-meta.md). Usa `.env.t13-meta`, nombre de proyecto con prefijo `rumbo-t13-meta-` y puertos locales libres. Conserva en la misma sesión de PowerShell el arreglo `$rumboMetaCompose` con esos parámetros. Registra la línea de prueba y confirma el callback. Luego envía `RUMBO T13 entrada de prueba` una sola vez desde el dispositivo autorizado.

Crea los usuarios ficticios y asigna únicamente esa conversación local al usuario de pruebas mientras se implementa T-15:

```powershell
docker @rumboMetaCompose exec -T backend python scripts/crear_usuarios_prueba.py

$rumboAsignar = @'
WITH candidata AS (
    SELECT min(c.id) AS id
    FROM crm.conversacion c
    JOIN crm.linea l ON l.id = c.linea_id
    WHERE c.estado = 'en_cola' AND l.es_prueba AND l.activa
      AND EXISTS (
        SELECT 1 FROM crm.mensaje m WHERE m.conversacion_id = c.id
          AND m.direccion = 'entrante' AND m.texto = 'RUMBO T13 entrada de prueba'
      )
    HAVING count(*) = 1
)
UPDATE crm.conversacion c
SET operador_id = u.id, estado = 'asignada', asignada_en = now()
FROM candidata, crm.usuario u
WHERE c.id = candidata.id AND u.email = 'funcionario1@rumbo.test'
RETURNING c.id;
'@
docker @rumboMetaCompose exec -T db psql -U postgres -d crm -v ON_ERROR_STOP=1 -c $rumboAsignar
```

Si se asignó una fila, conserva el ID interno mostrado. Usa la contraseña ficticia generada por el script en el cuadro de credenciales:

```powershell
$rumboApi = 'http://127.0.0.1:' + $env:BACKEND_PORT
$rumboConversacion = [long](Read-Host 'ID interno de la conversación de prueba')
$rumboCredencial = Get-Credential -UserName 'funcionario1@rumbo.test' -Message 'Contraseña local del usuario de prueba'
$rumboIngreso = @{
    email = $rumboCredencial.UserName
    contrasena = $rumboCredencial.GetNetworkCredential().Password
} | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri "$rumboApi/auth/ingresar" -ContentType 'application/json' -Body $rumboIngreso -SessionVariable rumboSesion | Out-Null

$rumboRuta = "$rumboApi/bandeja/conversaciones/$rumboConversacion/mensajes"
$rumboTexto = @{ tipo = 'texto'; texto = 'RUMBO T13 respuesta de prueba' } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri $rumboRuta -WebSession $rumboSesion -ContentType 'application/json' -Body $rumboTexto | Select-Object id, estado_entrega

$rumboImagen = @{
    tipo = 'imagen'
    imagen_meta_id = (Read-Host 'ID de una imagen de prueba ya cargada en la misma línea de Meta')
    texto = 'Imagen ficticia de T-13'
} | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri $rumboRuta -WebSession $rumboSesion -ContentType 'application/json' -Body $rumboImagen | Select-Object id, estado_entrega

docker @rumboMetaCompose logs --no-color backend | Select-String -SimpleMatch 'estado_guardado' | Select-Object -Last 3
```

Comprueba que llegan el texto y la imagen al dispositivo autorizado. Verifica los estados sin compartir los IDs de Meta ni el contenido del registro. Si se cambió el callback de la app, restaura el anterior antes de detener el proyecto de prueba.

## Incidencia del primer envío real

Meta rechazó el primer texto con `131030` cuando el CRM usó el BSUID. El mensaje quedó registrado como `fallido` sin identificador de Meta. La línea de prueba y su configuración coincidían y el webhook había entregado también un teléfono. El ajuste usa ese teléfono para la selección de destinatarios en la línea de prueba. La repetición del envío real con el ajuste se completó con éxito.

## Resultado de la prueba real

Paolo probó el commit `f364b19` con la línea y el dispositivo de WhatsApp autorizados, en un proyecto Docker dedicado. Envió un texto y una imagen PNG ficticia desde el endpoint de T-13. Confirmó que ambos se veían en WhatsApp y que la consulta de PostgreSQL devolvía el siguiente resultado.

| Mensaje | Estado registrado en PostgreSQL | Visible en el dispositivo |
|---|---|---|
| Texto | `entregado` | Sí |
| Imagen | `entregado` | Sí |

**Resultado: prueba real aprobada.**

## Aceptación automatizada

En Docker aislado con PostgreSQL real y una API de Meta simulada, `pytest -ra -W error` terminó con **142 aprobadas, 0 fallos y 0 omitidas** tras el ajuste de la línea de prueba. Ruff pasó en los tres archivos Python del ajuste. En la ejecución inicial también pasaron los seis grupos de pruebas SQL y Ruff en los diez archivos Python de T-13. La suite cubre BSUID y teléfono, ambas referencias de imagen, permisos, ventana vencida o ausente, respuesta incierta, rechazo y cambios de entrega fuera de orden. Para reproducir la suite, usa la [configuración aislada de T-12](aceptacion-t12-docker.md#repetir-en-windows) desde el worktree de T-13.
