-- Permisos sobre objetos concretos, DESPUÉS de crear el esquema (corre como crm_migraciones).

-- Metabase lee solo las vistas de reporte (RN-90). Las vistas corren con los permisos de su
-- dueño, así que metabase_lector no necesita acceso a las tablas.
GRANT SELECT ON rpt_lead, rpt_conversacion, rpt_jornada, rpt_seguimiento_programado TO metabase_lector;

-- Bitácora inmutable (RN-91): además del trigger, el backend no puede modificarla ni borrarla.
REVOKE UPDATE, DELETE ON auditoria FROM crm_app;
