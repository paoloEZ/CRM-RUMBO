-- Pruebas 30 a 39: equipos por sede, desborde y respuestas desde la app (esquema v1.5)
SET search_path = crm, public;
INSERT INTO sede (nombre, departamento_id, ciudad) VALUES ('P-Santa Cruz', 7, 'Santa Cruz'), ('P-La Paz', 2, 'La Paz'), ('P-Cobija', 9, 'Cobija');
INSERT INTO usuario (nombre, email, hash_contrasena, rol, estado_disponibilidad, ultima_senal_en, ultima_asignacion_en) VALUES
 ('Op A1','pa1@x.bo','x','operador','disponible',now(),now()-interval '1 h'),
 ('Op A2','pa2@x.bo','x','operador','disponible',now(),now()-interval '2 h'),
 ('Op B1','pb1@x.bo','x','operador','disponible',now(),now()-interval '5 h'),
 ('Op B2','pb2@x.bo','x','operador','disponible',now(),now()-interval '3 h');
INSERT INTO usuario_sede (usuario_id, sede_id)
 SELECT u.id, s.id FROM usuario u, sede s WHERE u.email IN ('pa1@x.bo','pa2@x.bo') AND s.nombre='P-Santa Cruz'
 UNION ALL SELECT u.id, s.id FROM usuario u, sede s WHERE u.email IN ('pb1@x.bo','pb2@x.bo') AND s.nombre='P-La Paz';
SELECT id AS sa FROM sede WHERE nombre='P-Santa Cruz' \gset
SELECT id AS sb FROM sede WHERE nombre='P-La Paz' \gset
SELECT id AS sc FROM sede WHERE nombre='P-Cobija' \gset

-- Consulta de rotación (modelo, sección 5.1) con equipo y desborde
PREPARE rotacion(smallint, boolean) AS
WITH tope AS (SELECT (valor)::text::int AS t FROM parametro WHERE clave = 'asignacion.tope_por_operador'),
carga AS (SELECT operador_id, count(*) AS n FROM conversacion WHERE estado IN ('asignada','en_atencion') GROUP BY operador_id),
equipo AS (SELECT usuario_id FROM usuario_sede WHERE sede_id = $1)
SELECT u.nombre,
       CASE WHEN $1 IS NOT NULL AND e.usuario_id IS NULL AND EXISTS (SELECT 1 FROM equipo)
            THEN 'desborde' ELSE 'rotacion' END AS motivo
FROM usuario u CROSS JOIN tope
LEFT JOIN carga c ON c.operador_id = u.id
LEFT JOIN equipo e ON e.usuario_id = u.id
WHERE u.activo AND u.recibe_asignaciones AND u.estado_disponibilidad = 'disponible'
  AND u.ultima_senal_en > now() - interval '2 minutes'
  AND coalesce(c.n,0) < coalesce(u.tope_conversaciones, tope.t)
  AND u.email LIKE 'p%@x.bo'
  AND ($1 IS NULL OR e.usuario_id IS NOT NULL OR NOT EXISTS (SELECT 1 FROM equipo) OR $2)
ORDER BY (e.usuario_id IS NULL), u.ultima_asignacion_en ASC NULLS FIRST, coalesce(c.n,0), u.id
LIMIT 1 FOR UPDATE OF u SKIP LOCKED;

\echo '30. Mismo operador dos veces en la misma sede (debe fallar):'
INSERT INTO usuario_sede (usuario_id, sede_id) SELECT usuario_id, sede_id FROM usuario_sede LIMIT 1;
\echo '31. Sede Santa Cruz, equipo disponible (espera Op A2, rotacion; B1 lleva más tiempo pero no es del equipo):'
EXECUTE rotacion(:sa, true);
UPDATE usuario SET estado_disponibilidad='pausa' WHERE email IN ('pa1@x.bo','pa2@x.bo');
\echo '32. Equipo en pausa, desborde activo (espera Op B1, desborde):'
EXECUTE rotacion(:sa, true);
\echo '33. Equipo en pausa, desborde inactivo (espera 0 filas):'
EXECUTE rotacion(:sa, false);
\echo '34. Sede sin equipo (Cobija), desborde inactivo (espera Op B1, rotacion):'
EXECUTE rotacion(:sc, false);
\echo '35. Línea corporativa sin sede (espera Op B1, rotacion):'
EXECUTE rotacion(NULL, false);

INSERT INTO linea (canal, nombre, numero_e164, externo_id, sede_id, es_prueba) VALUES
 ('whatsapp','P-Línea SC','+59170000001','P-PN-SC', :sa, true), ('whatsapp','P-Corporativa','+59170000002','P-PN-CO', NULL, true);
INSERT INTO contacto (nombre, telefono_e164) VALUES ('Prueba App', '+59170000099');
SELECT id AS ct FROM contacto WHERE telefono_e164='+59170000099' \gset
SELECT id AS lsc FROM linea WHERE externo_id='P-PN-SC' \gset
SELECT id AS lco FROM linea WHERE externo_id='P-PN-CO' \gset
SELECT id AS ub1 FROM usuario WHERE email='pb1@x.bo' \gset
SELECT id AS per FROM periodo LIMIT 1 \gset
INSERT INTO conversacion (contacto_id, linea_id) VALUES (:ct, :lsc) RETURNING id AS cv1 \gset
\echo '36. Mensaje desde la app: saliente sin usuario OK; entrante y con usuario deben fallar (2 errores):'
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, externo_id) VALUES (:cv1, 'saliente', 'app', 'Hola, te escribimos desde la sede', 'wamid.P-APP-1');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto) VALUES (:cv1, 'entrante', 'app', 'x');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, autor_usuario_id, texto) VALUES (:cv1, 'saliente', 'app', :ub1, 'x');
\echo '37. Asignación con motivo desborde (OK):'
UPDATE conversacion SET estado='asignada', operador_id=:ub1, asignada_en=now() WHERE id=:cv1;
INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo) VALUES (:cv1, :ub1, 'desborde');
\echo '38. Línea corporativa con lead de Cobija y vista rpt_conversacion:'
INSERT INTO lead (contacto_id, periodo_id, sede_id) VALUES (:ct, :per, :sc) RETURNING id AS ld \gset
INSERT INTO conversacion (contacto_id, linea_id, lead_id) VALUES (:ct, :lco, :ld);
SELECT linea, sede_linea, sede_atencion, hubo_desborde, respondida_desde_app FROM rpt_conversacion WHERE linea LIKE 'P-%' ORDER BY conversacion_id;
\echo '39. Parámetro de desborde y horario de domingo:'
SELECT valor FROM parametro WHERE clave='asignacion.desborde_activo';
SELECT dia_semana, hora_inicio, hora_fin FROM horario_atencion WHERE dia_semana IN (1,7) ORDER BY 1;
