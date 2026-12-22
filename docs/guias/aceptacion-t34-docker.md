# Aceptación de T-34 en Windows y Docker Desktop

Ejecutar desde la raíz del worktree de T-34. El ejemplo usa el proyecto `rumbo-t34-aceptacion`, los puertos locales 15434 y 18034 y una base de demostración. Si ese proyecto o esos puertos ya están en uso, elegir un nombre y puertos libres. El archivo de entorno se crea junto al worktree con valores de prueba generados para esta ejecución.

```powershell
$proyectoT34 = 'rumbo-t34-aceptacion'
$entornoT34 = Join-Path (Split-Path -Parent (Get-Location).Path) "$proyectoT34.env"
$clavesT34 = @(
    'POSTGRES_PASSWORD', 'CRM_MIGRACIONES_PASSWORD', 'CRM_APP_PASSWORD',
    'CRM_AUTOMATIZACION_PASSWORD', 'METABASE_LECTOR_PASSWORD', 'N8N_DB_PASSWORD',
    'METABASE_DB_PASSWORD', 'SECRETO_SESION', 'N8N_ENCRYPTION_KEY'
)
if (-not (Test-Path -LiteralPath $entornoT34)) {
    $lineasT34 = $clavesT34 | ForEach-Object { "$_=$([guid]::NewGuid().ToString('N'))" }
    $lineasT34 += 'ENTORNO=pruebas', 'DB_PORT=15434', 'BACKEND_PORT=18034'
    Set-Content -LiteralPath $entornoT34 -Value $lineasT34 -Encoding ascii
}

docker compose --env-file $entornoT34 -p $proyectoT34 up -d --build --wait db backend
docker compose --env-file $entornoT34 -p $proyectoT34 exec -T backend pytest -ra tests/test_alias_catalogo.py tests/test_catalogos.py tests/test_telefonos.py
docker compose --env-file $entornoT34 -p $proyectoT34 exec -T backend pytest -ra
```

La ejecución debe terminar sin fallos ni pruebas omitidas por falta de base. Para detener el proyecto de aceptación, usar el mismo archivo y nombre de proyecto.

```powershell
docker compose --env-file $entornoT34 -p $proyectoT34 down
```

## Integración con la vista previa

T-10 puede instanciar `CatalogoImportacion(sesion, tipo)` una vez por catálogo y reutilizarlo en las filas del archivo. Los tipos son `carrera`, `sede`, `linea`, `unidad_educativa` y `medio_conocimiento`. `resolver(valor)` entrega el `ref_id` para coincidencias `exacta` y `alias`, deja `sin_valor` para campos vacíos o descartados y devuelve `ambigua` o `desconocida` para revisión manual. Las líneas se comparan por nombre.

Al confirmar un alias desde la vista previa, el importador debe validar el rol de administradora y llamar a `confirmar_alias(valor, ref_id, creado_por)` dentro de la transacción de confirmación. Un `ref_id` nulo registra una decisión de dejar ese texto sin valor. Una confirmación repetida conserva el registro y su autor. Si otra confirmación ya guardó un destino distinto, `ErrorAlias` permite pedir que se recargue la vista previa.

La carga inicial reutiliza los alias provisionales de T-08 y el esquema de T-03. La conexión con P09 corresponde a T-10. Para la demo, la revisión de valores desconocidos es manual.
