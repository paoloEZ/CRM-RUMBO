SET search_path TO crm, public;
\echo '--- 21. Inscrito sin CI (debe funcionar) y repetido por teléfono + nombre (debe FALLAR)'
INSERT INTO inscrito (periodo_id, nombre_completo, nombre_normalizado, telefono_e164, importacion_id) VALUES (1, 'LUCIA PRUEBA ROJAS', 'lucia prueba rojas', '+59170000012', 1);
INSERT INTO inscrito (periodo_id, nombre_completo, nombre_normalizado, telefono_e164, importacion_id) VALUES (1, 'Lucía Prueba Rojas', 'lucia prueba rojas', '+59170000012', 1);
\echo '--- 22. Mismo nombre, otro teléfono, sin CI (debe funcionar: puede ser otra persona)'
INSERT INTO inscrito (periodo_id, nombre_completo, nombre_normalizado, telefono_e164, importacion_id) VALUES (1, 'LUCIA PRUEBA ROJAS', 'lucia prueba rojas', '+59170000009', 1);
\echo '--- 23. Fecha dudosa: inscrito con fecha NULL y texto original (debe funcionar)'
INSERT INTO inscrito (periodo_id, nombre_completo, nombre_normalizado, telefono_e164, fecha_inscripcion_original, fecha_dudosa, importacion_id) VALUES (1, 'NATALY ROJAS', 'nataly rojas', '+59170000011', '30/11/20026', true, 1);
\echo '--- 24. Volver a contactar con fecha (debe funcionar), sin fecha (debe FALLAR) e importada (debe FALLAR: RN-47)'
INSERT INTO gestion (contacto_id, tipo, resultado, ocurrida_en, proximo_contacto_en, usuario_id) VALUES (1, 'llamada', 'volver_a_contactar', now(), now() + interval '2 days', 1);
INSERT INTO gestion (contacto_id, tipo, resultado, ocurrida_en, usuario_id) VALUES (1, 'llamada', 'volver_a_contactar', now(), 1);
INSERT INTO gestion (contacto_id, tipo, resultado, ocurrida_en, origen) VALUES (1, 'llamada', 'no_contesta', now(), 'importacion');
\echo '--- 25. Resultado de gestión fuera de la lista (debe FALLAR)'
INSERT INTO gestion (contacto_id, tipo, resultado, ocurrida_en, usuario_id) VALUES (1, 'llamada', 'quizas', now(), 1);
\echo '--- 26. Alias repetido (debe FALLAR) y alias de carrera "otros" sin valor (cargado en datos iniciales)'
INSERT INTO alias_catalogo (tipo, texto_normalizado) VALUES ('carrera', 'otros');
SELECT tipo, texto_normalizado, ref_id FROM alias_catalogo WHERE tipo = 'carrera';
\echo '--- 27. Base de contactos con etiqueta y país Brasil (debe funcionar); sin etiqueta (debe FALLAR); país no permitido (debe FALLAR)'
INSERT INTO unidad_educativa (nombre, localidad) VALUES ('U.E. Colegio España', NULL);
WITH e AS (INSERT INTO etiqueta (nombre) VALUES ('Base: Colegio España nov 2026') RETURNING id)
INSERT INTO importacion (tipo, nombre_archivo, etiqueta_id, pais_por_defecto, unidad_educativa_id, hoja, creado_por)
SELECT 'base_contactos', 'colegio.xlsx', id, 'BR', 1, 'U.E. COLEGIO ESPAÑA CURSO AUXIL', 4 FROM e;
INSERT INTO importacion (tipo, nombre_archivo, pais_por_defecto, creado_por) VALUES ('base_contactos', 'sin_etiqueta.xlsx', 'BO', 4);
INSERT INTO importacion (tipo, nombre_archivo, periodo_id, pais_por_defecto, creado_por) VALUES ('inscritos', 'x.xlsx', 1, 'US', 4);
\echo '--- 27b. Contacto marcado sin WhatsApp (debe funcionar)'
UPDATE contacto SET sin_whatsapp = true WHERE id = 2;
\echo '--- 28. Identidad sin teléfono (BSUID) y contacto sin teléfono (debe funcionar)'
INSERT INTO contacto (nombre) VALUES (NULL);
INSERT INTO contacto_identidad (contacto_id, canal, externo_id, username) VALUES (currval('contacto_id_seq'), 'whatsapp', 'BO.1A2B3C4D5E6F', 'ana.estudia');
\echo '--- 29. Vista rpt_lead con columnas nuevas'
SELECT periodo, etapa, modalidad, medio_conocimiento, colegio FROM rpt_lead LIMIT 3;
