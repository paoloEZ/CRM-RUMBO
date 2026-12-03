# Rumbo · CRM de Marketing y Telemarketing

CRM propio para la Unidad de Marketing y Telemarketing de UNITEPC (9 sedes en Bolivia). Reúne en una sola bandeja las consultas que llegan por WhatsApp (unas 11 líneas), Facebook, Instagram y TikTok, las reparte entre los operadores y deja cada contacto con su ficha, su historial y su seguimiento hasta la inscripción. Reemplaza las bases en Excel y el CRM actual.

> **Estado:** diseño completo, en camino a la demo de mediados de diciembre de 2026. El código empieza en este mismo repositorio.

## Qué hay aquí

| Carpeta | Contenido |
|---|---|
| [`docs/`](docs/README.md) | Paquete de diseño: visión, especificación funcional, modelo de datos y esquema PostgreSQL, diseño de la IA, experiencia y pantallas, backlog de la demo y análisis de los Excel de origen |

Cuando empiece el desarrollo se sumarán `backend/` (FastAPI), `frontend/` (React + TypeScript + Vite), `infra/` (Docker Compose, Cloudflare Tunnel) y `n8n/` (flujos).

## Arquitectura en una línea

PostgreSQL 16 + pgvector · backend FastAPI (webhooks de Meta, asignación, tiempo real, IA con Gemini) · frontend React · n8n para tareas asíncronas · Metabase para reportes · todo en Docker Compose sobre Oracle Cloud Always Free.

## Reglas del repositorio

- **Sin datos personales.** El repositorio es público: ningún Excel real, número de teléfono, nombre o CI de un contacto. Los ejemplos de la documentación son ficticios o están enmascarados.
- **Sin secretos.** Tokens de Meta, claves de Gemini y contraseñas van en `.env`, que no se sube. Se versiona solo `.env.example`.
- Identificadores de historias (HU), reglas (RN) y requisitos (RNF) nunca se reutilizan.
- Zona horaria de referencia: `America/La_Paz`.
