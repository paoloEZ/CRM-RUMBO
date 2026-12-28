# Aceptación de T-11 en P09

En **Importaciones → Inscritos**, la administradora carga el informe de Plataforma en Excel o CSV, elige el periodo y puede indicar una sede para el archivo. El lector detecta encabezados desplazados y admite CI opcional, colegio y localidad. Los nombres de catálogos se resuelven por coincidencia exacta o alias. El informe original por fila y las advertencias de fechas dudosas quedan disponibles para auditoría.

El cruce aplica RN-41 por CI, teléfono válido y nombre normalizado con fecha de nacimiento, en ese orden. Los homónimos y los conflictos de identidad o de vínculo se muestran para revisión. Un teléfono probable puede distinguir dos filas para la reimportación (RN-42). Para vincular automáticamente un contacto por teléfono se exige estado válido. La reimportación actualiza el inscrito existente y conserva su vínculo confirmado.

Si una fila nueva trae un CI que contradice el vínculo confirmado, P09 la muestra para revisión y guarda el original en la bitácora de la importación. Se conservan los datos y el vínculo previos del inscrito, el contacto y la etapa del lead.

El cruce completa campos vacíos del contacto. Cuando hay un lead del mismo periodo, el contrato de T-20 lo pasa a `inscrito`, guarda el vínculo y registra el historial en la misma transacción. El reporte diario atribuye el evento al último operador del lead. P09 avisa si el contacto cruzado carece de un lead del periodo.

## Probar en Windows y Docker Desktop

Desde el worktree de T-11, prepara un archivo de entorno siguiendo la [guía de Docker aislado](aceptacion-t34-docker.md). Usa el proyecto `rumbo-t11-aceptacion`. El ejemplo emplea `DB_PORT=15411`, `BACKEND_PORT=18011` y `FRONTEND_PORT=15111`.

```powershell
$proyectoT11 = 'rumbo-t11-aceptacion'
$entornoT11 = Join-Path (Split-Path -Parent (Get-Location).Path) "$proyectoT11.env"
docker compose --env-file $entornoT11 -p $proyectoT11 up -d --build --wait db backend frontend
docker compose --env-file $entornoT11 -p $proyectoT11 exec -T backend pytest -ra
docker compose --env-file $entornoT11 -p $proyectoT11 exec -T frontend npm run build
docker compose --env-file $entornoT11 -p $proyectoT11 exec -T backend python scripts/crear_usuarios_prueba.py
```

Para ensayar en P09, agrega un prospecto y un lead ficticios a ese proyecto de prueba.

```powershell
@'
INSERT INTO crm.contacto (nombre, telefono_e164, tipo)
VALUES ('Prueba Ficticia T11', '+59170001291', 'prospecto')
ON CONFLICT (telefono_e164) DO NOTHING;
INSERT INTO crm.lead (contacto_id, periodo_id, canal_origen, operador_ultimo_id)
SELECT c.id, p.id, 'manual', u.id
FROM crm.contacto c CROSS JOIN crm.periodo p CROSS JOIN crm.usuario u
WHERE c.telefono_e164 = '+59170001291' AND p.codigo = '1/2027' AND u.email = 'funcionario1@rumbo.test'
ON CONFLICT (contacto_id, periodo_id) DO NOTHING;
'@ | docker compose --env-file $entornoT11 -p $proyectoT11 exec -T db psql -U postgres -d crm -v ON_ERROR_STOP=1
```

Abre [P09 en Docker Desktop](http://127.0.0.1:15111/importaciones) con `administradora1@rumbo.test`. En **Inscritos**, elige el periodo `1/2027` y carga este archivo CSV UTF-8.

```csv
Nombre completo;Celular;Fecha Inscripción
Prueba Ficticia T11;70001291;20/12/2026
Prueba Pendiente T11;24001292;30/11/20026
```

En una base de prueba recién preparada, el resumen debe mostrar un cruce por teléfono, un lead que pasó a **Inscrito**, una fila sin coincidencia y una fecha dudosa. Al cargar el mismo archivo de nuevo, deben quedar dos inscritos y cero nuevos cambios a la etapa **Inscrito**.
