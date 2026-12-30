# Cómo trabajamos en este repositorio

## Ramas

- `main` siempre funciona: se puede levantar con `docker compose up` y pasa las pruebas.
- Cada tarea del backlog va en su propia rama corta, nombrada con su ID: `t-09-normalizacion-telefonos`, `t-18-bandeja`.
- Arreglos sueltos que no son una tarea: `fix/<tema>`; documentación: `docs/<tema>`.
- Para publicar, Paolo autoriza expresamente el SHA, el repositorio público y la rama de destino. Antes del push verifica el SHA, la rama, la URL efectiva de push de `origin` y revisa el diff para descartar datos personales o secretos.
- La rama se integra a `main` por **squash** del candidato aprobado. Sigue el [procedimiento de publicación, revisión e integración](docs/guias/procedimiento-integracion-pr.md).
- Las versiones usan etiquetas anotadas como `demo-AAAA-MM-DD` y `piloto-0.1`.

## Mensajes de commit

Formato [Conventional Commits](https://www.conventionalcommits.org/es/v1.0.0/), en español y en imperativo:

```
<tipo>(<ámbito>): <qué hace, en minúscula y sin punto final>

<por qué, si no es obvio. Líneas de hasta 72 caracteres.>

Refs: T-09, RN-30
```

| Tipo | Para |
|---|---|
| `feat` | Una función nueva |
| `fix` | Un error corregido |
| `docs` | Solo documentación |
| `test` | Pruebas nuevas o corregidas |
| `refactor` | Cambio interno sin cambiar el comportamiento |
| `perf` | Mejora de rendimiento |
| `db` | Migraciones y cambios de esquema |
| `infra` | Docker, Cloudflare, despliegue |
| `build` | Dependencias y configuración de herramientas |
| `chore` | Mantenimiento que no entra en los anteriores |

Ámbitos habituales: `bandeja`, `asignacion`, `contactos`, `repositorio`, `ia`, `derivaciones`, `importacion`, `reportes`, `admin`, `auditoria`, `canales`, `frontend`, `n8n`, `docs`.

Ejemplos:

```
feat(importacion): detectar la fila de encabezados en archivos sin formato
fix(asignacion): no contar conversaciones en espera para el tope de 8
db: agregar marca sin_whatsapp a contacto
```

El pie `Refs:` enlaza el commit con el backlog (T-xx) y con la especificación (HU-xx, RN-xx, RNF-xx). Un cambio que rompe algo existente lleva `!` después del tipo (`feat(api)!:`) y una línea `BREAKING CHANGE:` en el pie.

## Backlog

Coordina con quien mantiene el generador antes de editar las tareas en `generar_backlog.py` o el texto en `plantilla.md`. Registra en `HECHAS` las integraciones verificadas en `main`. Regenera el CSV y el backlog con `python docs/05-backlog-demo/generar_backlog.py`.

## Antes de integrar a `main`

- El PR registra las verificaciones aplicables y sus resultados. Para cambios funcionales, reproduce la aceptación en Docker aislado. Para un PR documental, verifica los derivados y el alcance del diff.
- El Orquestador Maestro aprueba el SHA, la base y el árbol esperado. Si la rama partió de una base anterior, se usa el árbol combinado que pasó la aceptación. Paolo autoriza expresamente el squash de ese candidato.
- Si cambia una regla, la especificación (`docs/01`) se actualiza en el mismo pull request.
- Si cambia el esquema, va como migración nueva; `docs/02-modelo-de-datos/esquema_v1.sql` queda como referencia del diseño.
- Nada de datos personales ni secretos (ver [README](README.md#reglas-del-repositorio)).

## Convenciones de código

- Código, tablas y columnas en español sin tildes (`conversacion`, `fecha_inscripcion`); términos técnicos estándar en inglés cuando no tienen buena traducción (`webhook`, `payload`).
- Fechas y horas en UTC en la base de datos; se muestran en `America/La_Paz`.
- Python: formato y lint con Ruff. TypeScript: revisión de tipos con `tsc`; ESLint y Prettier están pendientes (AGENTS.md §9).
- Archivos de texto con finales de línea LF (lo asegura `.gitattributes`, también en Windows).
