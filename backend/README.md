# Backend

API en **Python + FastAPI** sobre PostgreSQL 16. Recibe los webhooks de Meta, reparte las conversaciones, envía los mensajes, mantiene el tiempo real por WebSocket y llama a Gemini para las funciones de IA.

> Se arma en T-04 (base), T-05 (inicio de sesión) y siguientes. Esta es la estructura prevista.

```
backend/
├── app/
│   ├── main.py              # crea la aplicación y monta los routers
│   ├── nucleo/              # configuración, sesión de BD, seguridad, logs, horario hábil
│   ├── canales/             # webhooks y envío: WhatsApp, Facebook, Instagram, TikTok
│   ├── tiempo_real/         # WebSocket para bandeja y supervisión
│   └── modulos/             # uno por módulo funcional (docs/01, sección 3)
│       ├── bandeja/         # M1
│       ├── asignacion/      # M2: rotación, cola, temporizadores
│       ├── contactos/       # M3: contactos, leads, ficha
│       ├── repositorio/     # M4: artículos y atajos
│       ├── ia/              # M5: Gemini, RAG, validaciones
│       ├── derivaciones/    # M6
│       ├── importacion/     # M7: importador flexible, normalización, cruce
│       ├── reportes/        # M8: exportaciones (los tableros van en Metabase)
│       ├── admin/           # M9: usuarios, líneas, catálogos, parámetros
│       └── auditoria/       # M10
├── migraciones/             # Alembic: versions/ (migraciones) y sql/ (SQL congelado que ejecutan)
├── scripts/                 # Tareas sueltas: recrear_base.py
├── tests/
├── pyproject.toml
└── Dockerfile
```

Cada módulo sigue el mismo patrón: `router.py` (endpoints), `servicio.py` (reglas de negocio), `modelos.py` (tablas) y `esquemas.py` (Pydantic).

## Migraciones

El esquema de la base se maneja con **Alembic**. Las migraciones corren como `crm_migraciones`, el dueño del esquema `crm`, con la URL de `DATABASE_URL_MIGRACIONES`. La tabla de versiones de Alembic también vive en `crm`.

- **Al levantar el backend** (`docker compose up`), el contenedor aplica primero las migraciones pendientes (`alembic upgrade head`) y después arranca la API.
- **La migración `0001`** crea el esquema de diseño v1.6 completo: 43 tablas, 4 vistas de reporte, funciones, triggers y datos iniciales. También da los permisos (Metabase solo lee las vistas `rpt_*`; el backend no puede modificar la bitácora). Ejecuta los archivos de `migraciones/sql/` en una sola transacción: si algo falla, no queda nada a medias.
- **Para empezar de cero** (borra todos los datos del CRM, no los de n8n ni Metabase):

  ```bash
  docker compose exec backend python scripts/recrear_base.py --si
  ```

  Se niega a correr si `ENTORNO=produccion`.

### Cómo cambiar el esquema

1. Crear una migración nueva: `docker compose exec backend alembic revision -m "agregar x a y"`. Se numera sola a continuación de la última.
2. Escribir el cambio en `upgrade()` con `op.execute("...")` o con las operaciones de Alembic, y su reversa en `downgrade()`.
3. Reflejar el cambio en el diseño: `docs/02-modelo-de-datos/esquema_v1.sql` (referencia), el modelo lógico y, si aplica, la especificación. Agregar o ajustar sus pruebas en `docs/02-modelo-de-datos/pruebas/`.
4. Nunca editar una migración ni un archivo de `migraciones/sql/` que ya esté en `main`: el SQL de `0001_esquema_inicial.sql` está congelado.

Comandos útiles:

```bash
docker compose exec backend alembic current          # versión aplicada
docker compose exec backend alembic history          # lista de migraciones
docker compose exec backend alembic upgrade head --sql   # ver el SQL sin aplicarlo
```
