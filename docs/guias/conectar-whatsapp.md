# Conectar WhatsApp con el número de prueba de Meta

Guía para T-07: conectar el entorno de desarrollo con la **Cloud API de WhatsApp** usando el número de prueba gratuito que Meta crea para cada app. Toma unos 30 minutos.

> **Qué se usa y qué no.** Una cuenta personal de desarrollador, el número de prueba de Meta y celulares propios o del equipo como destinatarios (hasta 5). Nada de la universidad: ni su portafolio en Meta ni sus líneas. Las líneas reales de las sedes se conectan después, con el portafolio de la universidad y su verificación.

## Antes de empezar

- El entorno de Docker funcionando (`docker compose ps` con `db` y `backend` en *healthy*).
- Una cuenta de Facebook personal.
- Un celular con WhatsApp para recibir los mensajes de prueba.

## 1. Crear la app en Meta

1. Entra a **https://developers.facebook.com** e inicia sesión con tu cuenta de Facebook. Si es la primera vez, regístrate como desarrollador (pide verificar un teléfono o correo).
2. Ve a **Mis apps → Crear app**.
3. Elige el caso de uso para **conectar con clientes por WhatsApp**.
4. Ponle un nombre que deje claro que es de pruebas, por ejemplo `Rumbo Pruebas`.
5. Si te pide un **portafolio comercial**, crea uno propio de prueba. No uses el de la universidad.

Al terminar, Meta crea automáticamente una cuenta de WhatsApp de prueba, un **número de prueba** y algunas plantillas ya aprobadas, entre ellas `hello_world`.

## 2. Copiar los datos al `.env`

Abre `notepad .env` en `C:\Dev Projects\CRM-RUMBO` y completa estas cuatro líneas:

| Variable | Dónde está en Meta |
|---|---|
| `META_WHATSAPP_TOKEN` | **Configuración básica → Paso 1. Probar** (también aparece como **WhatsApp → API Setup**) → **Generar token de acceso**. Es temporal: vence en 24 horas. |
| `META_WHATSAPP_PHONE_NUMBER_ID` | **Identificador del número de teléfono** (Phone Number ID). El identificador de la cuenta de WhatsApp Business (WABA ID), que también aparece en el panel, se usa para las suscripciones de la cuenta. |
| `META_APP_SECRET` | **Configuración de la app → Básica → Clave secreta de la app** → Mostrar. |
| `META_VERIFY_TOKEN` | No viene de Meta: es una palabra que inventas, solo con letras y números (por ejemplo `rumboverifica2026`). La vas a escribir también en Meta en el paso 5. |

Guarda y aplica los cambios (el backend se recrea con las variables nuevas):

```powershell
docker compose up -d backend
```

## 3. Agregar tu celular como destinatario

El número de prueba solo puede escribir a números que registres:

1. En **WhatsApp → API Setup**, en el campo **To** (Para), entra a **administrar la lista de números**.
2. Agrega el celular de prueba autorizado en formato internacional.
3. Te llega un código por WhatsApp: ingrésalo para confirmar.

## 4. Enviar el primer mensaje desde Rumbo

Enviar primero `hello_world` desde el panel de Meta al destinatario autorizado. Una vez recibido, comprobar el mismo envío desde Rumbo:

```powershell
$rumboDestinatario = Read-Host 'Número autorizado de prueba, con prefijo internacional'
docker compose exec backend python scripts/probar_meta.py $rumboDestinatario
```

Con tu número, sin espacios. Debe decir **"Mensaje enviado"** y te llega a WhatsApp un "Hello World" del número de prueba. Si falla, el script explica el error (ver también la sección de problemas).

## 5. Recibir mensajes: túnel y webhook

Meta avisa de cada mensaje llamando a una URL pública. El túnel de Cloudflare le da a tu PC una URL así sin abrir puertos. **Por el túnel solo pasan los webhooks**: el inicio de sesión, la documentación y los datos no quedan expuestos.

1. Levanta el túnel y busca su URL:

   ```powershell
   docker compose --profile tunel up -d tunel
   docker compose logs tunel
   ```

   En el registro aparece una dirección como `https://palabras-al-azar.trycloudflare.com`.

2. (Opcional) Comprueba el filtro: abre `https://palabras-al-azar.trycloudflare.com/salud` en el navegador. Debe responder **No encontrado**: es lo correcto.

3. En Meta, ve a **Paso 2. Configuración de producción → Configurar webhooks** (también aparece como **WhatsApp → Configuration → Webhook → Editar**):
   - **URL de devolución de llamada:** `https://palabras-al-azar.trycloudflare.com/webhooks/meta`
   - **Token de verificación:** el mismo `META_VERIFY_TOKEN` de tu `.env`
   - **Verificar y guardar.** En `docker compose logs backend` aparece `webhook de Meta verificado`.

4. En **Campos del webhook**, suscríbete a **messages**. Comprueba también que la aplicación de prueba aparece en `GET /<WABA_ID>/subscribed_apps`. Si falta, el responsable de Meta registra la aplicación con `POST /<WABA_ID>/subscribed_apps` y vuelve a comprobar con `GET`.

5. Responde desde tu celular al "Hello World". En los registros del backend debe aparecer:

   ```
   webhook de Meta recibido objeto=whatsapp_business_account campos=['messages'] mensajes=1 estados=0
   ```

   El registro solo muestra tipos y cantidades, nunca el texto ni el número.

## 6. Guardar los mensajes en el CRM

El CRM solo guarda los mensajes de las líneas que conoce. Registra el número de prueba como línea de una sede (usa el `META_WHATSAPP_PHONE_NUMBER_ID` del `.env`):

```powershell
docker compose exec backend python scripts/registrar_linea.py --sede Cochabamba --prueba
```

Para confirmar persistencia con un remitente autorizado, sigue la [validación privada de T-12](validacion-t12-meta.md). La guía usa una base separada y devuelve solo el conteo de mensajes guardados.

Si dice `entrante_sin_linea`, el número no está registrado: revisa el paso anterior.

Cuando no estés probando, apaga el túnel con `docker compose stop tunel`.

## Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| Código **190** al enviar | El token temporal venció (dura 24 horas). Genera otro en API Setup, actualiza `META_WHATSAPP_TOKEN` y ejecuta `docker compose up -d backend`. |
| Código **131030** | Tu número no está en la lista de destinatarios (paso 3). |
| Código **100** | `META_WHATSAPP_PHONE_NUMBER_ID` tiene el ID de la cuenta en lugar del ID del número. |
| Meta no puede verificar la URL | El token de verificación no coincide, el backend no se recreó después de editar el `.env`, o la URL no termina en `/webhooks/meta`. |
| Los mensajes dejaron de llegar | El túnel se reinició y cambió de URL. Mira la nueva con `docker compose logs tunel` y actualízala en Meta (paso 5.3). |
| `webhook con firma inválida` en los registros | `META_APP_SECRET` no es el de esta app. |
| `falta META_APP_SECRET` en los registros | Completa el `.env` y ejecuta `docker compose up -d backend`. |
| `mensaje para una línea no registrada` en los registros | Registra la línea (paso 6). |

## Después

- **Coexistencia (RN-19):** con los números reales de las sedes, suscríbete también a **smb_message_echoes**. Así el CRM guarda lo que se responde desde la app WhatsApp Business o WhatsApp Web, marcado como "respondido desde la app". El historial que Meta sincroniza al conectar el número no se importa.
- Para la demo, usa un token de usuario del sistema vigente y un túnel con URL fija. [Configuración de T-27](aceptacion-t27-docker.md#3-activar-la-url-fija-para-whatsapp)
