# Aceptación de T-10 en P09

P09 permite importar archivos CSV o Excel desde `/importaciones`. La API y la pantalla exigen el rol de administradora. La vista previa identifica la fila de encabezados, permite cambiarla y conserva la posición de las columnas repetidas. Los nombres y apellidos se pueden asociar al mismo campo. Las columnas de historial se pueden dejar sin asociar. La siguiente carga con el mismo encabezado recupera el mapeo aplicado más reciente.

Los valores ambiguos o desconocidos aparecen por fila. La administradora puede elegir una entrada del catálogo o dejar el campo sin valor. En una coincidencia ambigua se muestran las opciones con el mismo nombre normalizado. En los casos desconocidos, **Guardar alias** conserva esa decisión para otras cargas cuando se confirma la importación.

La confirmación exige un periodo y una campaña existente o nueva. La sede, el colegio y el responsable del archivo son opcionales. El primer registro aplicable de cada teléfono en el archivo recibe la etiqueta de origen y completa los campos vacíos de un contacto existente. Se conserva el nombre de perfil de la fila en la auditoría de origen. Se completa el perfil de WhatsApp cuando el contacto ya tiene una sola identidad de ese canal y el perfil está vacío.

Las filas con teléfono probable se aplican si la administradora selecciona expresamente el número sugerido. Las demás quedan en la descarga, junto con las filas con teléfono inválido o vacío. Se registran los resultados de cada fila y la importación queda en la bitácora. Repetir la misma confirmación devuelve el resultado anterior.

## Comprobar el recorrido en Windows y Docker Desktop

Desde la raíz del worktree de T-10, prepara un archivo de entorno exclusivo siguiendo los pasos de la [guía de T-34](aceptacion-t34-docker.md). Cambia el nombre del proyecto a `rumbo-t10-aceptacion` y los puertos a `DB_PORT=15410`, `BACKEND_PORT=18010` y `FRONTEND_PORT=15110`.

```powershell
$proyectoT10 = 'rumbo-t10-aceptacion'
$entornoT10 = Join-Path (Split-Path -Parent (Get-Location).Path) "$proyectoT10.env"
docker compose --env-file $entornoT10 -p $proyectoT10 up -d --build --wait db backend frontend
docker compose --env-file $entornoT10 -p $proyectoT10 exec -T backend python scripts/crear_usuarios_prueba.py
docker compose --env-file $entornoT10 -p $proyectoT10 exec -T backend pytest -ra
docker compose --env-file $entornoT10 -p $proyectoT10 exec -T frontend npm run build
```

Abre [Importaciones en el entorno de prueba](http://127.0.0.1:15110/importaciones) con `administradora1@rumbo.test` y la contraseña ficticia generada por el script. Guarda este contenido como CSV UTF-8 y usa **Leer archivo**.

```csv
Base ficticia
;Nombre;Teléfono;Sede
;Prueba Ficticia;70001001;Sede Ficticia
;Prueba Ficticia;70001001;Sede Ficticia
;Prueba Inválida;sin teléfono;Otros
```

P09 debe detectar el encabezado en la fila 2. Selecciona **Cochabamba** para `Sede Ficticia` y marca **Guardar alias**. Elige un periodo y crea una campaña ficticia. Pulsa **Guardar importación**. El resumen debe mostrar una fila nueva, una duplicada y una con error. Descarga las filas con errores y comprueba que el CSV incluye la fila con teléfono inválido. Si vuelves a leer el archivo, la sede debe aparecer reconocida por el alias guardado y el teléfono debe coincidir con el contacto existente. Las pruebas cubren el reintento, la conservación de datos, la selección de un colegio homónimo y el rechazo a operadores y administradores técnicos.
