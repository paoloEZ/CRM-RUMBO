# T-26 · Datos ficticios para la demo

El recorrido usa dos bases de contactos con formatos distintos y un informe de inscritos. Todos los registros son sintéticos. Los tres Excel están en [la carpeta de ejemplos](../../backend/tests/fixtures/t26).

## Preparar Docker Desktop en Windows

Desde la raíz del worktree, ejecuta estos comandos en PowerShell. Cada ejecución crea un proyecto nuevo para que los conteos de la demo partan de una base vacía. Ajusta los puertos si están ocupados.

```powershell
$proyectoT26 = 'rumbo-t26-aceptacion-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$entornoT26 = ".env.$proyectoT26"
$claves = 'POSTGRES_PASSWORD','CRM_MIGRACIONES_PASSWORD','CRM_APP_PASSWORD','CRM_AUTOMATIZACION_PASSWORD','METABASE_LECTOR_PASSWORD','N8N_DB_PASSWORD','METABASE_DB_PASSWORD','SECRETO_SESION','N8N_ENCRYPTION_KEY'
$valores = foreach ($clave in $claves) { "$clave=$([guid]::NewGuid().ToString('N'))" }
$valores + @('ENTORNO=pruebas','DB_PORT=15426','BACKEND_PORT=18026','FRONTEND_PORT=15126','METABASE_PORT=13026') |
    Set-Content -LiteralPath $entornoT26 -Encoding ascii
$opcionesT26 = @('--env-file',$entornoT26,'-p',$proyectoT26)
docker compose @opcionesT26 up -d --build --wait db backend frontend
docker compose @opcionesT26 exec -T backend pytest -q tests/test_datos_demo_t26.py
docker compose @opcionesT26 exec -T backend python scripts/crear_usuarios_prueba.py
```

Entra a [Importaciones](http://localhost:15126/importaciones) con `administradora1@rumbo.test` y la contraseña ficticia que imprime el script.

## P09 · Importar contactos

1. Lee [01-contactos-preuniversitario.xlsx](../../backend/tests/fixtures/t26/01-contactos-preuniversitario.xlsx) con **Bolivia** como país por defecto. P09 detecta el encabezado en la fila 2 y une **Nombres** y **Apellidos**. En la revisión de `Sede Demo Valle`, elige **Cochabamba** y marca **Guardar alias**. Selecciona el período **1/2027**, crea la campaña **T26 Preuniversitario** y usa ese nombre también como etiqueta. Confirma y descarga los errores. Debe haber **3 contactos nuevos y 1 error** por el teléfono inválido.
2. Lee [02-contactos-colegio.xlsx](../../backend/tests/fixtures/t26/02-contactos-colegio.xlsx) con **Brasil** como país por defecto. La vista previa debe mostrar **2 contactos nuevos y 1 existente**. El existente es Alba, con el mismo teléfono y un nombre distinto en el segundo archivo. Las columnas repetidas **Fecha** quedan sin asociar y Clara queda marcada **Sin WhatsApp**. Confirma en el mismo período con una campaña y etiqueta **T26 Colegio**. Las dos cargas dejan **5 contactos únicos** y conservan el nombre de Alba de la primera base.

## P09 · Cruzar inscritos

Después de confirmar ambas bases, prepara las fechas de nacimiento para el cruce por nombre, la atribución a los operadores de prueba y las dos filas de la jornada anterior. El script completa las fechas que la importación de contactos dejó sin asociar. Se puede repetir en el mismo día y conserva los campos ya confirmados.

```powershell
docker compose @opcionesT26 exec -T backend python -m scripts.preparar_t26
```

En **Inscritos**, elige **1/2027** y carga [03-inscritos-plataforma.xlsx](../../backend/tests/fixtures/t26/03-inscritos-plataforma.xlsx). El encabezado está en **B7**. El cruce debe mostrar **2 coincidencias por teléfono, 1 por nombre y fecha de nacimiento y 3 leads inscritos**. Los dos contactos homónimos dejan **1 fila en revisión**, que también tiene una fecha de inscripción dudosa. Repite la carga para comprobar que quedan **0 nuevos cambios de etapa**.

## P10 · Mostrar el informe

En [Reportes](http://localhost:15126/reportes), consulta el día del cruce en hora de Bolivia. El diario debe mostrar **2 inscripciones verificadas en Cochabamba y 1 en Ivirgarzama**. Consulta después el intervalo que imprime el script, desde la jornada anterior hasta el día del cruce. En el consolidado deben aparecer **3 inscripciones y 10 recibidos**. Descarga el Excel de seis hojas y coteja las cifras de **Consolidado** con la pantalla.

Detén solamente el proyecto de este ensayo al terminar. El comando conserva su volumen ficticio.

```powershell
docker compose @opcionesT26 down
```
