# Infraestructura

Todo corre con **Docker Compose**: PostgreSQL 16 con pgvector, backend, frontend, n8n y Metabase. En producción se publica con **Cloudflare Tunnel** sobre un servidor Oracle Cloud Always Free.

> Se arma en T-02 (entorno de desarrollo) y T-27 (entorno de la demo).

```
infra/
├── docker-compose.yml        # desarrollo
├── docker-compose.demo.yml   # ajustes para la demo
├── postgres/                 # scripts de arranque (extensiones, roles)
└── cloudflared/              # configuración del túnel (sin credenciales)
```

Las variables van en un `.env` en la raíz del repositorio, copiado de `.env.example`. El `.env` nunca se sube.
