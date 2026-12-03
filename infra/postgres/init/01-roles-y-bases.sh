#!/bin/bash
# Se ejecuta una sola vez, cuando el volumen de PostgreSQL está vacío.
# Crea los roles del modelo de datos (docs/02, sección 6), el esquema crm
# y las bases internas de n8n y Metabase.
# Los permisos sobre tablas y vistas concretas se dan en las migraciones (T-03).
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v pw_migraciones="$CRM_MIGRACIONES_PASSWORD" \
  -v pw_app="$CRM_APP_PASSWORD" \
  -v pw_automatizacion="$CRM_AUTOMATIZACION_PASSWORD" \
  -v pw_lector="$METABASE_LECTOR_PASSWORD" \
  -v pw_n8n="$N8N_DB_PASSWORD" \
  -v pw_metabase="$METABASE_DB_PASSWORD" <<'SQL'
-- Roles del CRM
CREATE ROLE crm_migraciones LOGIN PASSWORD :'pw_migraciones';
CREATE ROLE crm_app LOGIN PASSWORD :'pw_app';
CREATE ROLE crm_automatizacion LOGIN PASSWORD :'pw_automatizacion';
CREATE ROLE metabase_lector LOGIN PASSWORD :'pw_lector';

-- Usuarios de las bases internas de n8n y Metabase
CREATE ROLE n8n LOGIN PASSWORD :'pw_n8n';
CREATE ROLE metabase LOGIN PASSWORD :'pw_metabase';
CREATE DATABASE n8n OWNER n8n;
CREATE DATABASE metabase OWNER metabase;

-- Nadie entra a la base crm salvo los roles del CRM
REVOKE ALL ON DATABASE crm FROM PUBLIC;
GRANT CONNECT ON DATABASE crm TO crm_migraciones, crm_app, crm_automatizacion, metabase_lector;
GRANT CREATE ON DATABASE crm TO crm_migraciones;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- Extensiones (requieren superusuario; el esquema las da por creadas)
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Esquema de la aplicación, propiedad del rol de migraciones
CREATE SCHEMA crm AUTHORIZATION crm_migraciones;
GRANT USAGE ON SCHEMA crm TO crm_app, crm_automatizacion, metabase_lector;

-- Lo que crm_migraciones cree en crm queda disponible para el backend.
-- Las excepciones (por ejemplo, sin DELETE en auditoria) se aplican en las migraciones.
ALTER DEFAULT PRIVILEGES FOR ROLE crm_migraciones IN SCHEMA crm
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO crm_app;
ALTER DEFAULT PRIVILEGES FOR ROLE crm_migraciones IN SCHEMA crm
  GRANT USAGE, SELECT ON SEQUENCES TO crm_app;

-- Búsqueda por defecto en crm para todos los roles del CRM
ALTER ROLE crm_migraciones SET search_path = crm, public;
ALTER ROLE crm_app SET search_path = crm, public;
ALTER ROLE crm_automatizacion SET search_path = crm, public;
ALTER ROLE metabase_lector SET search_path = crm, public;
SQL

echo "Rumbo: roles, esquema crm y bases de n8n y Metabase creados."
