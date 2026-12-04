-- Permisos que deben existir ANTES de crear las tablas (corre como crm_migraciones).
-- Repite lo que hace infra/postgres/init/01-roles-y-bases.sh para el esquema, de modo que
-- la migración también funcione después de recrear el esquema (scripts/recrear_base.py).

GRANT USAGE ON SCHEMA crm TO crm_app, crm_automatizacion, metabase_lector;

-- Todo lo que crm_migraciones cree en crm queda disponible para el backend.
ALTER DEFAULT PRIVILEGES FOR ROLE crm_migraciones IN SCHEMA crm
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO crm_app;
ALTER DEFAULT PRIVILEGES FOR ROLE crm_migraciones IN SCHEMA crm
  GRANT USAGE, SELECT ON SEQUENCES TO crm_app;
