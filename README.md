# Rumbo · CRM de Marketing y Telemarketing

CRM propio para la Unidad de Marketing y Telemarketing de una universidad privada de Bolivia, con 8 sedes. Reúne en una sola bandeja las consultas que llegan por WhatsApp (unas 11 líneas), Facebook, Instagram y TikTok, las reparte entre los operadores y deja cada contacto con su ficha, su historial y su seguimiento hasta la inscripción. Reemplaza las bases en Excel y el CRM actual.

> **Estado:** desarrollo en curso. Demostración institucional el 26 de diciembre de 2026 y congelamiento propuesto el 23. Consultar el [backlog y guion](docs/05-backlog-demo/backlog-y-guion.md).

## Qué hay aquí

| Carpeta | Contenido |
|---|---|
| [`docs/`](docs/README.md) | Paquete de diseño: visión, especificación funcional, modelo de datos y esquema PostgreSQL, diseño de la IA, experiencia y pantallas, backlog de la demo y análisis de los Excel de origen |
| [`backend/`](backend/README.md) | API en FastAPI: webhooks de Meta, asignación, tiempo real, IA |
| [`frontend/`](frontend/README.md) | Aplicación web en React + TypeScript + Vite |
| [`infra/`](infra/README.md) | Docker Compose, PostgreSQL, Cloudflare Tunnel |
| [`n8n/`](n8n/README.md) | Flujos exportados de n8n |

Cómo se trabaja (ramas, mensajes de commit, revisión): [CONTRIBUTING.md](CONTRIBUTING.md). Para retomar el trabajo (estado, pendientes y método, también para una IA): [AGENTS.md](AGENTS.md).

## Cómo levantarlo

Con Docker Desktop instalado:

```bash
cp .env.example .env    # y reemplazar cada "cambiar-..." por una clave propia
docker compose up -d
```

La interfaz queda en http://localhost:5173, la API en http://localhost:8000, n8n en http://localhost:5678 y Metabase en http://localhost:3000. Detalles, roles de base de datos y comandos útiles: [infra/README.md](infra/README.md).

## Arquitectura en una línea

PostgreSQL 16 + pgvector · backend FastAPI (webhooks de Meta, asignación, tiempo real, IA con Gemini) · frontend React · n8n para tareas asíncronas · Metabase para reportes · todo en Docker Compose sobre Oracle Cloud Always Free.

## Reglas del repositorio

- **Sin datos personales.** El repositorio es público: ningún Excel real, número de teléfono, nombre o CI de un contacto. Los ejemplos de la documentación son ficticios o están enmascarados.
- **Sin secretos.** Tokens de Meta, claves de Gemini y contraseñas van en `.env`, que no se sube. Se versiona solo `.env.example`.
- Identificadores de historias (HU), reglas (RN) y requisitos (RNF) nunca se reutilizan.
- Zona horaria de referencia: `America/La_Paz`.
