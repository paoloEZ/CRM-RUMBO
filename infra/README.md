# Infraestructura

Todo corre con **Docker Compose**. El archivo base está en la raíz del repositorio ([`compose.yaml`](../compose.yaml)). Esta carpeta guarda los scripts de arranque de PostgreSQL y el script de respaldo de la demo.

## Servicios

| Servicio | Imagen | En tu PC | Para qué |
|---|---|---|---|
| `db` | `pgvector/pgvector:0.8.7-pg16` | `localhost:5432` | PostgreSQL 16 con pgvector y pg_trgm |
| `backend` | se construye desde `backend/` (Python 3.13) | http://localhost:8000/salud | API FastAPI, con recarga automática |
| `frontend` | se construye desde `frontend/` (Node 24, Vite 8.4) | http://localhost:5173 | Interfaz; reenvía `/api` y `/ws` al backend |
| `n8n` | `docker.n8n.io/n8nio/n8n:3.4.3` | http://localhost:5678 | Automatizaciones |
| `metabase` | `metabase/metabase:v0.64.1` | http://localhost:3000 | Tableros de reportes |
| `tunel` (solo con `--profile tunel`) | `cloudflare/cloudflared:2026.12.0` | URL pública `*.trycloudflare.com` | Que Meta llegue a los webhooks; por el túnel solo pasan las rutas `/webhooks/` |

Los puertos se publican solo en `127.0.0.1`: nadie en la red de la oficina puede entrar a tu entorno. Las versiones están fijadas a propósito; se actualizan cambiando la etiqueta y probando.

## Primera vez

Requisitos: Docker Desktop (en Windows, con WSL 2) y unos 4 GB de memoria libres para los cinco servicios.

```bash
cp .env.example .env          # en PowerShell: Copy-Item .env.example .env
# editar .env y reemplazar cada "cambiar-..." por una clave propia
docker compose up -d
docker compose ps             # db y backend deben verse "healthy"
```

Luego abrir http://localhost:5173: la página debe decir **Backend: ok**. n8n y Metabase piden crear su usuario administrador la primera vez.

¿Poca memoria? Levanta solo lo necesario para programar: `docker compose up -d db backend frontend`.

## Base de datos

Al crearse el volumen por primera vez, [`postgres/init/01-roles-y-bases.sh`](postgres/init/01-roles-y-bases.sh) prepara:

| Rol | Puede | Lo usa |
|---|---|---|
| `crm_migraciones` | Es dueño del esquema `crm`; crea y modifica tablas | Migraciones de Alembic, al arrancar el backend |
| `crm_app` | Leer y escribir datos en `crm`; no puede crear ni borrar tablas | Backend |
| `crm_automatizacion` | Solo entrar al esquema; sus permisos se darán en una migración cuando n8n los necesite | n8n |
| `metabase_lector` | Solo las vistas `rpt_*` (la migración `0001` le da `SELECT`) | Metabase |
| `n8n`, `metabase` | Solo sus propias bases internas, sin acceso a `crm` | n8n y Metabase |

Las extensiones `vector` y `pg_trgm` se crean aquí porque necesitan superusuario.

Las tablas no las crea este script: las crea la **migración inicial**, que el backend aplica solo al arrancar (ver [backend/README.md](../backend/README.md#migraciones)). Para empezar de cero sin tocar n8n ni Metabase: `docker compose exec backend python scripts/recrear_base.py --si`.

Este script corre **una sola vez**. Si cambias contraseñas o el script, hay que borrar el volumen (se pierden los datos locales, también los de n8n y Metabase):

```bash
docker compose down -v
docker compose up -d
```

Para conectarte con un cliente (DBeaver, pgAdmin): `localhost:5432`, base `crm`, usuario `crm_app` o `crm_migraciones`.

## Comandos útiles

```bash
docker compose logs -f backend        # ver registros de un servicio
docker compose restart backend        # reiniciar uno
docker compose build backend          # reconstruir tras cambiar requirements.txt
docker compose exec db psql -U postgres -d crm
docker compose down                   # detener todo (los datos quedan en los volúmenes)
```

## Entorno de la demo

[`compose.demo.yaml`](../compose.demo.yaml) se aplica sobre el archivo base. Compila el frontend estático y ejecuta el backend sin recarga. El perfil `tunel-demo` conecta el nombre fijo de Cloudflare al puerto interno de webhooks. La [guía de T-27](../docs/guias/aceptacion-t27-docker.md) prepara el entorno de prueba, la URL fija y un respaldo que se puede restaurar en otro proyecto.
