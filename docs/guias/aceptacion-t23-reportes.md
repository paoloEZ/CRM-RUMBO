# T-23 · Informe de telemarketing

P10 (`/reportes`) está disponible para la administradora. Un rango inclusivo en hora de Bolivia muestra el diario por fecha, funcionario y sede, y el consolidado general, por funcionario y por sede. La descarga incluye ambas vistas, los indicadores y los pendientes del último día. El libro conserva el orden de RN-82 con fechas, horas y cifras de Excel. Cada descarga queda en la bitácora.

## Cómo se calculan las cifras

- Inscripciones verificadas. `rpt_jornada` cuenta los leads distintos que el cruce llevó a `inscrito` en cada fila diaria y los atribuye al último operador del lead. La fecha es la de la transición en Bolivia. Si la misma persona se inscribe en dos períodos, se cuentan ambos leads. Reimportar una inscripción confirmada conserva el conteo.
- El consolidado suma las filas del diario. Las conversaciones y las personas que aparecen en distintas jornadas pueden contarse en cada una. El rendimiento se agrupa por identificador de funcionario. Cuando coinciden los nombres, el consolidado añade el identificador junto al nombre en pantalla y en Excel.
- Respuesta = conversaciones respondidas ÷ (respondidas + pendientes). Cumplimiento = seguimientos cumplidos ÷ programados según `rpt_seguimiento_programado`. Conversión = inscripciones verificadas ÷ nuevos interesados del período. Una inscripción puede corresponder a un interesado de un período anterior. El indicador queda vacío cuando el denominador vale cero.
- Los pendientes corresponden al último día del rango. Se informa el identificador interno de la conversación, el responsable, la sede y las horas transcurridas desde el último mensaje entrante hasta el cierre del día, o hasta el momento de consulta si todavía no cerró. La aplicación de WhatsApp cuenta como respuesta. La IA por sí sola deja el pendiente.

## Aceptación en Windows con Docker Desktop

En un worktree de T-23, desde PowerShell, genera un archivo de entorno exclusivo y levanta PostgreSQL, el backend y el frontend. Elige puertos libres si ya usas alguno de estos.

```powershell
$claves = 'POSTGRES_PASSWORD','CRM_MIGRACIONES_PASSWORD','CRM_APP_PASSWORD','CRM_AUTOMATIZACION_PASSWORD','METABASE_LECTOR_PASSWORD','N8N_DB_PASSWORD','METABASE_DB_PASSWORD','SECRETO_SESION','N8N_ENCRYPTION_KEY'
$valores = foreach ($clave in $claves) { "$clave=$([guid]::NewGuid().ToString('N'))" }
$valores + @('ENTORNO=pruebas','DB_PORT=15423','BACKEND_PORT=18023','FRONTEND_PORT=15123','METABASE_PORT=13023') |
    Set-Content -LiteralPath .env.t23 -Encoding ascii
$opciones = @('--env-file','.env.t23','-p','rumbo-aceptacion-t23')
docker compose @opciones up -d --build --wait db backend frontend
docker compose @opciones exec -T backend pytest -q
docker compose @opciones exec -T frontend npm run build
```

Después de las pruebas, carga la jornada ficticia una vez en el volumen de este proyecto y crea usuarios de prueba.

```powershell
docker compose @opciones exec -T db sh -c 'PGPASSWORD=$CRM_MIGRACIONES_PASSWORD psql -h localhost -U crm_migraciones -d crm -v ON_ERROR_STOP=1 -f /esquema/pruebas/pruebas6_informe.sql'
docker compose @opciones exec backend python scripts/crear_usuarios_prueba.py
```

1. Ingresa en `http://localhost:15123/reportes` con `administradora1@rumbo.test` y la contraseña que imprime el script. Consulta del 9 al 10 de diciembre de 2026. La fila `Func 1 / I-Cochabamba` del 10 debe mostrar una inscripción verificada, ocho mensajes recibidos y las horas 07:45 y 22:00.
2. Abre **Consolidado**. Debe mostrar una inscripción, dos pendientes al 10 de diciembre y los desgloses por funcionario y sede. Al consultar del 10 al 12 debe mostrar 50 % de cumplimiento y cero pendientes al 12.
3. Descarga el Excel y compara las hojas **Diario**, **Consolidado**, **Por funcionario**, **Por sede**, **Indicadores** y **Pendientes al cierre** con la pantalla. Comprueba que la ruta esté restringida al ingresar con `funcionario1@rumbo.test`.

## Lectura desde Metabase

Para consultar las mismas fuentes en Metabase, inicia el servicio con `docker compose @opciones up -d metabase`. Configura una base PostgreSQL con servidor `db`, puerto `5432`, base `crm` y usuario `metabase_lector`. Usa la contraseña generada en `.env.t23`. El lector tiene acceso a `crm.rpt_jornada`, `crm.rpt_seguimiento_programado` y `crm.rpt_jornada_pendiente`, además de las vistas de reporte preexistentes. Para agrupar por funcionario en consultas propias, `crm.rpt_jornada_detalle` incluye `funcionario_id`. La descarga Excel está disponible desde P10. Para instalaciones fuera de Compose, configura `DATABASE_URL_REPORTES` con la conexión de solo lectura.

Cuando termines, detén este proyecto con `docker compose @opciones down` para conservar los datos ficticios del volumen.
