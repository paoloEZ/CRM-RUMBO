-- Pruebas del esquema (ver README). Datos ficticios.
SET search_path TO crm, public;
\set ON_ERROR_STOP 0
-- Datos base
INSERT INTO sede (nombre, departamento_id, ciudad) VALUES ('Cochabamba - Campus Central', 3, 'Cochabamba'), ('Guayaramerín', 8, 'Guayaramerín');
INSERT INTO carrera (nombre, area) VALUES ('Medicina', 'Salud'), ('Ingeniería de Sistemas', 'Tecnología');
INSERT INTO periodo (codigo, captacion_desde, captacion_hasta) VALUES ('1/2027', '2026-10-01', '2027-02-28');
INSERT INTO usuario (nombre, email, hash_contrasena, rol, estado_disponibilidad, ultima_senal_en, ultima_asignacion_en) VALUES
  ('Op A', 'a@x', 'h', 'operador', 'disponible', now(), now() - interval '5 min'),
  ('Op B', 'b@x', 'h', 'operador', 'disponible', now(), NULL),
  ('Op C', 'c@x', 'h', 'operador', 'pausa', now(), now() - interval '1 hour'),
  ('Adm',  'd@x', 'h', 'administradora', 'disponible', now(), NULL);
UPDATE usuario SET recibe_asignaciones = false WHERE email = 'd@x';
INSERT INTO linea (canal, nombre, numero_e164, externo_id, sede_id, es_prueba) VALUES ('whatsapp', 'Prueba', '+15550001111', 'PNID1', 2, true);
INSERT INTO contacto (nombre, telefono_e164, sexo, edad_declarada, edad_declarada_en) VALUES ('Ana Prueba', '+59173000001', 'femenino', 18, '2026-11-27');

\echo '--- 1. Conversación abierta duplicada (debe FALLAR)'
INSERT INTO conversacion (contacto_id, linea_id) VALUES (1, 1);
INSERT INTO conversacion (contacto_id, linea_id) VALUES (1, 1);

\echo '--- 2. Estado asignada sin operador (debe FALLAR)'
UPDATE conversacion SET estado = 'asignada' WHERE id = 1;

\echo '--- 3. Selección por rotación RN-01/RN-03 (debe elegir Op B: nunca recibió)'
WITH tope AS (SELECT (valor)::text::int AS t FROM parametro WHERE clave = 'asignacion.tope_por_operador'),
carga AS (SELECT operador_id, count(*) n FROM conversacion WHERE estado IN ('asignada','en_atencion') GROUP BY operador_id)
SELECT u.nombre FROM usuario u CROSS JOIN tope LEFT JOIN carga c ON c.operador_id = u.id
WHERE u.activo AND u.recibe_asignaciones AND u.estado_disponibilidad = 'disponible'
  AND u.ultima_senal_en > now() - interval '2 min'
  AND coalesce(c.n,0) < coalesce(u.tope_conversaciones, tope.t)
ORDER BY u.ultima_asignacion_en ASC NULLS FIRST, coalesce(c.n,0), u.id
LIMIT 1 FOR UPDATE OF u SKIP LOCKED;

\echo '--- 4. Asignar correctamente (debe funcionar)'
UPDATE conversacion SET estado = 'asignada', operador_id = 2, asignada_en = now(),
  primera_respuesta_vence_en = now() + interval '10 min' WHERE id = 1;
INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo) VALUES (1, 2, 'rotacion');
\echo '--- 5. Segunda asignación vigente para la misma conversación (debe FALLAR)'
INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo) VALUES (1, 1, 'toma');

\echo '--- 6. Mensaje duplicado de Meta (debe FALLAR el segundo)'
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, externo_id, estado_entrega) VALUES (1, 'entrante', 'prospecto', 'Hola, info de medicina', 'wamid.A1', 'recibido');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, externo_id, estado_entrega) VALUES (1, 'entrante', 'prospecto', 'Hola, info de medicina', 'wamid.A1', 'recibido');

\echo '--- 7. Lead calificado sin carrera (debe FALLAR)'
INSERT INTO lead (contacto_id, periodo_id, etapa) VALUES (1, 1, 'calificado');
\echo '--- 8. Lead nuevo y luego calificado con carrera y sede (debe funcionar)'
INSERT INTO lead (contacto_id, periodo_id, canal_origen, linea_origen_id) VALUES (1, 1, 'whatsapp', 1);
UPDATE lead SET carrera_id = 1, sede_id = 2, etapa = 'calificado' WHERE contacto_id = 1;
\echo '--- 9. Segundo lead mismo periodo (debe FALLAR)'
INSERT INTO lead (contacto_id, periodo_id) VALUES (1, 1);
\echo '--- 10. Lead perdido sin motivo (debe FALLAR)'
UPDATE lead SET etapa = 'perdido' WHERE id = 1;
\echo '--- 11. Lead inscrito sin registro de inscrito (debe FALLAR)'
UPDATE lead SET etapa = 'inscrito' WHERE id = 1;

\echo '--- 12. Cruce: importar inscrito y vincular (debe funcionar)'
INSERT INTO importacion (tipo, nombre_archivo, periodo_id, creado_por) VALUES ('inscritos', 'inscritos.xlsx', 1, 4);
INSERT INTO inscrito (periodo_id, ci, nombre_completo, nombre_normalizado, telefono_e164, carrera_texto, carrera_id, sede_id, importacion_id, contacto_id, estado_cruce, metodo_cruce, cruzado_en)
  VALUES (1, '1234567', 'Ana Prueba Soto', 'ana prueba soto', '+59173000001', 'MEDICINA', 1, 2, 1, 1, 'automatico', 'telefono', now());
UPDATE contacto SET ci = '1234567' WHERE id = 1;
UPDATE lead SET etapa = 'inscrito', inscrito_id = 1 WHERE id = 1;
\echo '--- 13. Inscrito repetido CI+periodo (debe FALLAR)'
INSERT INTO inscrito (periodo_id, ci, nombre_completo, nombre_normalizado, importacion_id) VALUES (1, '1234567', 'Ana Prueba Soto', 'ana prueba soto', 1);

\echo '--- 14. Cierre sin motivo (debe FALLAR)'
UPDATE conversacion SET estado = 'cerrada', cerrada_en = now() WHERE id = 1;
\echo '--- 15. Cierre correcto y nueva conversación del mismo contacto (debe funcionar)'
UPDATE conversacion_asignacion SET fin = now(), motivo_fin = 'cierre' WHERE conversacion_id = 1 AND fin IS NULL;
UPDATE conversacion SET estado = 'cerrada', cerrada_en = now(), motivo_cierre = 'resuelta' WHERE id = 1;
INSERT INTO conversacion (contacto_id, linea_id) VALUES (1, 1);

\echo '--- 16. Promoción sin fin de vigencia (debe FALLAR)'
INSERT INTO articulo (tipo, titulo, responsable_id) VALUES ('promocion', 'Beca anticipada', 4);
\echo '--- 17. Artículo con versión (debe funcionar) y atajo repetido publicado (debe FALLAR)'
BEGIN;
INSERT INTO articulo (tipo, titulo, atajo, carrera_id, sede_id, estado, responsable_id) VALUES ('ficha_carrera', 'Medicina en Guayaramerín', 'medicina-gyr', 1, 2, 'publicado', 4);
INSERT INTO articulo_version (articulo_id, numero, contenido, creado_por) VALUES (currval('articulo_id_seq'), 1, 'Matrícula... cuotas...', 4);
UPDATE articulo SET version_actual_id = currval('articulo_version_id_seq') WHERE id = currval('articulo_id_seq');
COMMIT;
INSERT INTO articulo (tipo, titulo, atajo, estado, responsable_id) VALUES ('guion', 'Otro', 'medicina-gyr', 'publicado', 4);

\echo '--- 18. Auditoría inmutable (debe FALLAR el UPDATE)'
INSERT INTO auditoria (usuario_id, accion, entidad, entidad_id) VALUES (4, 'conversacion.tomar', 'conversacion', '1');
UPDATE auditoria SET accion = 'x';

\echo '--- 19. Vistas de reporte'
SELECT periodo, etapa, carrera, sede, sexo, rango_edad, inscrito, ficha_completa FROM rpt_lead;
SELECT linea, sede_linea, estado, motivo_cierre, operador FROM rpt_conversacion ORDER BY conversacion_id;
