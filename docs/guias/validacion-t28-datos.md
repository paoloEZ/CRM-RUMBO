# T-28-B · Validación de datos de la demo

## Condición para el ensayo integral

T-27 se integró en `main` en `b2adf8210b63b0016b2f0c997a33f2500a685264`. La guía de T-27 registra el arranque local, la verificación local del webhook y la restauración de un respaldo. Sigue pendiente la aceptación operativa de la URL fija con las cuentas de prueba autorizadas de Cloudflare y Meta. Antes del primer ensayo integral, registra esa confirmación y el SHA del candidato. [PR #38](https://github.com/paoloEZ/CRM-RUMBO/pull/38) · [Guía de T-27](aceptacion-t27-docker.md)

Mientras se confirma la URL, se puede ejecutar el guion de datos en local con los tres [Excel ficticios de T-26](../../backend/tests/fixtures/t26).

## Preparación en Windows con Docker Desktop

1. En un worktree propio, registra el SHA de `main` actualizado y el SHA que vas a ensayar. Usa una sesión de PowerShell sin variables heredadas de otros proyectos.
2. Sigue el [arranque local de T-27](aceptacion-t27-docker.md#1-arrancar-la-demo-local) con un proyecto `rumbo-demo-*` nuevo, puertos libres y su propio volumen. Configura `ENTORNO=pruebas` para obtener una línea base sin temporizadores. Para esta validación local, deja vacías las variables de Meta y arranca `db`, `backend` y `frontend`.
3. Comprueba `/api/salud`, crea los usuarios ficticios con el script de T-27 e inicia sesión con la administradora ficticia. Usa una base recién inicializada para repetir el recorrido desde la primera carga.

## Recorrido y criterios de aceptación

| Paso | Acción | Resultado esperado con la base aislada |
| --- | --- | --- |
| P09 · Preuniversitario | En **Importaciones**, elige Bolivia y lee [01-contactos-preuniversitario.xlsx](../../backend/tests/fixtures/t26/01-contactos-preuniversitario.xlsx). Resuelve **Sede Demo Valle** como **Cochabamba**, marca **Guardar alias**, selecciona **1/2027** y usa **T26 Preuniversitario** como campaña y etiqueta. Confirma y descarga los errores. | Encabezado en la fila 2, 3 contactos nuevos y un CSV con 1 error de teléfono. El alias queda guardado. |
| P09 · Colegio | Lee [02-contactos-colegio.xlsx](../../backend/tests/fixtures/t26/02-contactos-colegio.xlsx) con Brasil como país por defecto. Confirma para **1/2027** con campaña y etiqueta **T26 Colegio**. | 2 nuevos y 1 existente, 5 contactos únicos entre las dos cargas. Se conserva el nombre confirmado en la primera base. Las dos columnas **Fecha** quedan sin mapear y hay 1 contacto marcado **Sin WhatsApp**. |
| Preparar el cruce | Ejecuta `docker @demo exec -T backend python -m scripts.preparar_t26` con las opciones de Compose del arranque. Registra el rango que imprime en hora de Bolivia. | Fechas de nacimiento, atribuciones y filas de la jornada anterior preparadas, según la [guía de T-26](aceptacion-t26-datos-ficticios.md#p09--cruzar-inscritos). |
| P09 · Inscritos | En **Inscritos**, elige **1/2027**, carga [03-inscritos-plataforma.xlsx](../../backend/tests/fixtures/t26/03-inscritos-plataforma.xlsx) y repite la carga. | Encabezado en B7, 2 coincidencias por teléfono y 1 por nombre y fecha de nacimiento. Hay 3 leads inscritos y 1 fila homónima en revisión con fecha de inscripción dudosa. La repetición genera 0 transiciones a inscrito. |
| P10 · Diario | Abre **Reportes** y elige el día del cruce en hora de Bolivia. Coteja la columna **Inscripciones verificadas** con `crm.rpt_jornada` para ese día. | 2 inscripciones en Cochabamba y 1 en Ivirgarzama. La suma de la vista es 3. |
| P10 · Consolidado y descarga | Consulta de la jornada anterior al día del cruce, ambas fechas incluidas. Descarga el Excel y abre **Consolidado**. | 3 inscripciones verificadas y 10 recibidos en el consolidado y el Excel. El libro tiene las seis hojas descritas en la [guía de T-23](aceptacion-t23-reportes.md#aceptación-en-windows-con-docker-desktop). |
| Acceso | Repite la comprobación de acceso de P09, inscritos, P10 y descarga con un operador, un administrador técnico y una sesión anónima. | Administradora habilitada. Las rutas devuelven HTTP 403 a los otros dos roles y HTTP 401 a la sesión anónima. |
| Plan B de datos | Antes de incorporar actividad de WhatsApp, respalda y restaura la base ficticia en otro proyecto con `crm_respaldo`, según la [guía de T-27](aceptacion-t27-docker.md#2-crear-y-restaurar-el-respaldo). Inicia sesión y consulta los totales con el mismo rango. | SHA-256 del respaldo verificada. Se conservan los contactos y las inscripciones y se puede volver a descargar el Excel con las mismas cifras. |

En el ensayo integral, si se añade actividad de bandeja, registra su incremento por fecha, sede y operador. Coteja las cifras del diario, `rpt_jornada`, consolidado y Excel con los incrementos registrados. Usa **10 recibidos** como referencia de la línea base ficticia.

Para cotejar el diario desde PowerShell, busca en el resultado la fecha del cruce en Bolivia.

```powershell
docker @demo exec -T db psql -X --username=postgres --dbname=crm --set=ON_ERROR_STOP=1 --command 'SELECT fecha, sum(inscripciones_verificadas) AS verificadas FROM crm.rpt_jornada GROUP BY fecha ORDER BY fecha;'
```

## Registro de ejecución

### Validación local

El 30/12/2026 se validó el código de `b2adf8210b63b0016b2f0c997a33f2500a685264` en Docker Desktop, con `compose.demo.yaml`, frontend estático Nginx, `ENTORNO=pruebas` y una base ficticia exclusiva. El recorrido se comprobó por HTTP a través de Nginx, con inicio de sesión, archivos originales de T-26 y consultas a PostgreSQL. Las pantallas `/importaciones` y `/reportes` sirvieron la aplicación. La interacción visual queda para los ensayos con navegador.

| Comprobación | Resultado observado |
| --- | --- |
| Arranque | Nginx validó su configuración. `/api/salud` confirmó base operativa y Alembic en `t23_precision_jornada`. |
| P09 | 3 y 2 contactos nuevos. El segundo Excel tuvo 1 existente y ambas columnas **Fecha** quedaron sin mapear. Se verificaron 5 contactos únicos, el nombre confirmado en la primera base, el alias **Sede Demo Valle → Cochabamba**, 1 contacto sin WhatsApp y el CSV con 1 error de teléfono. |
| Cruce de inscritos, 1/2027 | 2 por teléfono, 1 por nombre y fecha de nacimiento, 3 leads inscritos y 1 fila homónima en revisión con fecha dudosa. La segunda carga generó 0 nuevas transiciones. |
| Diario del 30/12/2026 | Cochabamba 2, Ivirgarzama 1. `crm.rpt_jornada` sumó 3 inscripciones verificadas. |
| Consolidado y Excel, del 29 al 30/12/2026 | 3 inscripciones verificadas y 10 recibidos en la API y en la hoja **Consolidado**. El Excel se abrió y contenía las 6 hojas previstas. |
| Acceso | Administradora habilitada. Vista previa, cruce, informe y Excel respondieron con HTTP 401 sin sesión y HTTP 403 para operador y administrador técnico. |
| Recuperación local | Se verificó la huella y se restauró el respaldo en `crm_respaldo` de otro proyecto. La administradora volvió a iniciar sesión. Se conservaron los 5 contactos, el alias, las 3 inscripciones y los 10 recibidos. Se repitieron las comprobaciones de permisos, la consulta de `rpt_jornada` y la descarga del Excel de 6 hojas. |
| Regresión en otro proyecto aislado | 288 pruebas del backend aprobadas con `pytest -o addopts= -ra -W error`. |

Huella SHA-256 del respaldo local de datos ficticios `DD6EAFA8E67067A295DA09813E2CA12E0E51DC5C87C7D0E5898F9854C7DB9E01`.

Docker agotó su rango automático de subredes. Se usaron subredes privadas libres en los proyectos de la prueba, tal como indica la guía de T-27.

### Ensayos integrales

Pendientes de la aceptación operativa de T-27. Crea una entrada por cada uno de los dos ensayos con fecha y hora de Bolivia, SHA del candidato, evidencia de aceptación de T-27, roles, período y rango consultado, conteos de P09 y cruce, diario y Excel de P10, conciliación de la actividad adicional, evidencia de recuperación, incidencias y resultado. Conserva las credenciales y los respaldos fuera del repositorio.
