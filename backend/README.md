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
├── migraciones/             # Alembic (T-03), parte de docs/02-modelo-de-datos/esquema_v1.sql
├── tests/
├── pyproject.toml
└── Dockerfile
```

Cada módulo sigue el mismo patrón: `router.py` (endpoints), `servicio.py` (reglas de negocio), `modelos.py` (tablas) y `esquemas.py` (Pydantic).
