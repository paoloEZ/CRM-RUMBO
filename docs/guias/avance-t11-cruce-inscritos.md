# Avance de T-11 · Lector y cruce exacto

El lector usa la carga de Excel y CSV de T-10 y admite la planilla de Plataforma con CI opcional, encabezado desplazado y colegio con localidad. Las fechas fuera del periodo o con edad fuera del rango de RN-46 quedan vacías con su valor original y su marca de revisión.

El cruce toma contactos vigentes y prueba, en orden, CI, teléfono válido y nombre normalizado con fecha de nacimiento. Un teléfono probable puede estar guardado en un contacto por decisión explícita en T-10. Para un inscrito, una celda clasificada como probable por RN-30 requiere revisión y queda fuera del cruce automático por teléfono. Una coincidencia exacta con varios contactos queda para revisión. El lector conserva los casos sin coincidencia y permite preparar las dos claves de reimportación de RN-42.

La aceptación de T-11 requiere T-20 en `main`. Al integrarla, quedará por comprobar la transición del lead a `inscrito`, el vínculo con el registro de Plataforma y la consulta de esos eventos desde T-23. Este avance se valida con el lector y el cruce en memoria.

## Probar en Windows y Docker Desktop

Desde el worktree de T-11, prepara un archivo de entorno siguiendo la [guía de Docker aislado](aceptacion-t34-docker.md). Usa el proyecto `rumbo-t11-aceptacion` y puertos libres. El ejemplo usa `DB_PORT=15411` y `BACKEND_PORT=18011`.

```powershell
$proyectoT11 = 'rumbo-t11-aceptacion'
$entornoT11 = Join-Path (Split-Path -Parent (Get-Location).Path) "$proyectoT11.env"
docker compose --env-file $entornoT11 -p $proyectoT11 up -d --build --wait db backend
docker compose --env-file $entornoT11 -p $proyectoT11 exec -T backend pytest -ra tests/test_lectura_inscritos.py tests/test_cruce_inscritos.py tests/test_vista_previa_contactos.py
docker compose --env-file $entornoT11 -p $proyectoT11 exec -T backend pytest -ra
```

Las pruebas generan una planilla ficticia y validan los tres criterios, los homónimos, las fechas dudosas y la compatibilidad con contactos guardados por T-10 en PostgreSQL. Deben pasar sin omisiones por falta de base.
