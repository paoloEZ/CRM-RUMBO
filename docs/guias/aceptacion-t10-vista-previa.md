# Vista previa de contactos en P09

Este primer incremento de T-10 permite revisar archivos CSV o Excel desde `/importaciones`. La API y la pantalla exigen el rol de administradora. La vista previa identifica la fila de encabezados, permite cambiarla y conserva la posición de las columnas repetidas. Los nombres y apellidos se pueden asociar al mismo campo. Las columnas de historial se pueden dejar sin asociar.

Los valores ambiguos o desconocidos aparecen por fila. La administradora puede elegir una entrada del catálogo o dejar el campo sin valor. En una coincidencia ambigua se muestran las opciones con el mismo nombre normalizado. Las decisiones quedan en la vista previa. La confirmación que guarda contactos y alias pertenece al siguiente incremento de T-10.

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
;Prueba Ficticia;70001002;Campus Florida
```

P09 debe detectar el encabezado en la fila 2 y mostrar dos contactos nuevos. Solo `Sede Ficticia` requiere una decisión. Selecciona una sede existente o **Dejar sin valor** y comprueba que quedan cero valores por revisar. Las pruebas incluyen un colegio homónimo en dos localidades y verifican que un operador o un administrador técnico reciben 403 en la API.
