-- Prueba 41: informe diario (vista rpt_jornada) contra una jornada simulada del 10/12/2026.
-- Cada comprobación que no coincide lanza un ERROR; se esperan 0. Datos ficticios.
SET search_path = crm, public;

INSERT INTO sede (nombre, departamento_id, ciudad) VALUES ('I-Cochabamba', 3, 'Cochabamba'), ('I-Ivirgarzama', 3, 'Ivirgarzama');
SELECT id AS scb FROM sede WHERE nombre = 'I-Cochabamba' \gset
SELECT id AS siv FROM sede WHERE nombre = 'I-Ivirgarzama' \gset
INSERT INTO usuario (nombre, email, hash_contrasena, rol) VALUES ('Func 1', 'if1@x.bo', 'x', 'operador'), ('Func 2', 'if2@x.bo', 'x', 'operador');
SELECT id AS f1 FROM usuario WHERE email = 'if1@x.bo' \gset
SELECT id AS f2 FROM usuario WHERE email = 'if2@x.bo' \gset
INSERT INTO linea (canal, nombre, numero_e164, externo_id, sede_id, es_prueba) VALUES
  ('whatsapp',  'I-WA Cochabamba',    '+59171000100', 'I-WA-CB', :scb, true),
  ('messenger', 'I-FB Ivirgarzama',   NULL,           'I-FB-IV', :siv, true),
  ('tiktok',    'I-TikTok nacional',  NULL,           'I-TT',    NULL, true);
SELECT id AS lwa FROM linea WHERE externo_id = 'I-WA-CB' \gset
SELECT id AS lfb FROM linea WHERE externo_id = 'I-FB-IV' \gset
SELECT id AS ltt FROM linea WHERE externo_id = 'I-TT' \gset
SELECT id AS per FROM periodo LIMIT 1 \gset

INSERT INTO contacto (nombre, telefono_e164) VALUES ('I Uno', '+59171000101') RETURNING id AS c1 \gset
INSERT INTO contacto (nombre) VALUES ('I Dos') RETURNING id AS c2 \gset
INSERT INTO contacto (nombre) VALUES ('I Tres') RETURNING id AS c3 \gset
INSERT INTO contacto (nombre, telefono_e164) VALUES ('I Cuatro', '+59171000104') RETURNING id AS c4 \gset
INSERT INTO contacto (nombre, telefono_e164) VALUES ('I Cinco', '+59171000105') RETURNING id AS c5 \gset
INSERT INTO contacto (nombre, telefono_e164) VALUES ('I Seis', '+59171000106') RETURNING id AS c6 \gset

-- Leads: c1 nace el 10/12 (interesado nuevo, con intención); c4 a c6 vienen de antes
INSERT INTO lead (contacto_id, periodo_id, sede_id, operador_ultimo_id, creado_en, intencion_inscripcion_en)
  VALUES (:c1, :per, :scb, :f1, '2026-12-10 09:00-04', '2026-12-10 09:10-04') RETURNING id AS ld1 \gset
INSERT INTO lead (contacto_id, periodo_id, sede_id, creado_en) VALUES
  (:c4, :per, :scb, '2026-12-01 10:00-04'), (:c5, :per, :scb, '2026-12-01 10:00-04'), (:c6, :per, :scb, '2026-12-01 10:00-04');
SELECT id AS ld4 FROM lead WHERE contacto_id = :c4 \gset
SELECT id AS ld5 FROM lead WHERE contacto_id = :c5 \gset
SELECT id AS ld6 FROM lead WHERE contacto_id = :c6 \gset

-- Jornada de Func 1: entra 07:45, pausa al mediodía, sale 22:00
INSERT INTO usuario_estado_historial (usuario_id, estado, desde) VALUES
  (:f1, 'disponible', '2026-12-10 07:45-04'), (:f1, 'pausa', '2026-12-10 13:00-04'),
  (:f1, 'disponible', '2026-12-10 14:00-04'), (:f1, 'desconectado', '2026-12-10 22:00-04');

-- c1 por WhatsApp de Cochabamba, atendido por Func 1
INSERT INTO conversacion (contacto_id, linea_id, lead_id) VALUES (:c1, :lwa, :ld1) RETURNING id AS cv1 \gset
INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo, inicio) VALUES (:cv1, :f1, 'rotacion', '2026-12-10 09:00-04');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en) VALUES
  (:cv1, 'entrante', 'prospecto', 'Hola', '2026-12-10 09:00-04'),
  (:cv1, 'entrante', 'prospecto', 'Info de Derecho', '2026-12-10 09:01-04');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, autor_usuario_id, tipo, texto, creado_en) VALUES
  (:cv1, 'saliente', 'operador', :f1, 'texto', 'Hola, te cuento', '2026-12-10 09:05-04'),
  (:cv1, 'saliente', 'operador', :f1, 'texto', 'Aquí la información', '2026-12-10 09:06-04'),
  (:cv1, 'saliente', 'operador', :f1, 'plantilla', 'Seguimiento', '2026-12-10 16:00-04');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en) VALUES
  (:cv1, 'entrante', 'prospecto', 'Y el costo?', '2026-12-10 21:50-04');   -- queda pendiente
INSERT INTO derivacion (conversacion_id, contacto_id, lead_id, tipo, datos, creada_por, creada_en)
  VALUES (:cv1, :c1, :ld1, 'inscripcion', '{}', :f1, '2026-12-10 12:00-04');
INSERT INTO lead_etapa_historial (lead_id, etapa_anterior, etapa_nueva, origen, creado_en)
  VALUES (:ld1, 'derivado', 'inscrito', 'sistema', '2026-12-10 18:00-04');

-- c2 por Messenger de Ivirgarzama: llega en la cola, la recibe Func 1, la responden desde la app
INSERT INTO conversacion (contacto_id, linea_id) VALUES (:c2, :lfb) RETURNING id AS cv2 \gset
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en) VALUES (:cv2, 'entrante', 'prospecto', 'Buenas', '2026-12-10 10:00-04');
INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo, inicio) VALUES (:cv2, :f1, 'rotacion', '2026-12-10 10:03-04');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en) VALUES (:cv2, 'saliente', 'app', 'Hola, ¿en qué te ayudamos?', '2026-12-10 10:04-04');

-- c3 por TikTok (sin sede), de Func 2: solo responde la IA, queda pendiente
INSERT INTO conversacion (contacto_id, linea_id) VALUES (:c3, :ltt) RETURNING id AS cv3 \gset
INSERT INTO conversacion_asignacion (conversacion_id, usuario_id, motivo, inicio) VALUES (:cv3, :f2, 'rotacion', '2026-12-10 11:00-04');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en) VALUES (:cv3, 'entrante', 'prospecto', 'Precio?', '2026-12-10 11:00-04');
INSERT INTO mensaje (conversacion_id, direccion, autor_tipo, texto, creado_en) VALUES (:cv3, 'saliente', 'ia', 'Te cuento...', '2026-12-10 11:01-04');

-- Gestiones de Func 1
INSERT INTO gestion (contacto_id, lead_id, tipo, resultado, ocurrida_en, usuario_id, proposito) VALUES
  (:c4, :ld4, 'llamada', 'interesado', '2026-12-10 15:00-04', :f1, 'base_datos');
INSERT INTO gestion (contacto_id, lead_id, tipo, resultado, ocurrida_en, proximo_contacto_en, usuario_id, proposito) VALUES
  (:c5, :ld5, 'llamada', 'volver_a_contactar', '2026-12-10 17:00-04', '2026-12-11 10:00-04', :f1, 'recuperacion'),
  (:c6, :ld6, 'mensaje', 'volver_a_contactar', '2026-12-10 17:30-04', '2026-12-12 10:00-04', :f1, 'seguimiento');
INSERT INTO gestion (contacto_id, lead_id, tipo, resultado, ocurrida_en, usuario_id, proposito) VALUES
  (:c5, :ld5, 'llamada', 'interesado', '2026-12-11 10:15-04', :f1, 'recuperacion');   -- cumple lo programado de c5

-- Cierre de jornada de Func 1 en Cochabamba
INSERT INTO jornada (usuario_id, fecha, sede_id, comentarios_recibidos, observaciones) VALUES (:f1, '2026-12-10', :scb, 5, 'Línea caída 10 min');

\echo '41. Informe diario del 10/12/2026:'
SELECT funcionario, sede, hora_inicio, hora_fin, messenger_recibidos AS msg, whatsapp_recibidos AS wa, comentarios_recibidos AS com,
       tiktok_recibidos AS tt, total_recibidos AS rec, respuestas_a_entrantes AS resp, seguimientos_enviados AS seg,
       contactos_a_base_de_datos AS base, recuperacion_de_interesados AS recu, total_enviados AS env,
       conversaciones_respondidas AS respond, conversaciones_pendientes AS pend, interesados_nuevos AS nuevos,
       interesados_en_seguimiento AS en_seg, interesados_con_intencion AS intenc, derivados_a_asesor AS deriv,
       inscripciones_verificadas AS inscr, observaciones
FROM rpt_jornada WHERE fecha = '2026-12-10' AND sede IN ('I-Cochabamba', 'I-Ivirgarzama', 'Otra')
  AND funcionario IN ('Func 1', 'Func 2', 'App WhatsApp', 'IA (fuera de horario)')
ORDER BY funcionario, sede;

DO $$
DECLARE r record; esperado text; obtenido text; fallas int := 0;
BEGIN
  FOR r IN SELECT * FROM (VALUES
    -- funcionario, sede, valores esperados en el orden de la consulta de abajo
    ('Func 1', 'I-Cochabamba',  '07:45:00|22:00:00|0|3|5|0|8|2|2|1|1|6|1|1|1|2|1|1|1|Línea caída 10 min'),
    ('Func 1', 'I-Ivirgarzama', '07:45:00|22:00:00|1|0|0|0|1|0|0|0|0|0|0|0|0|0|0|0|0|'),
    ('App WhatsApp', 'I-Ivirgarzama', '||0|0|0|0|0|1|0|0|0|1|0|0|0|0|0|0|0|'),
    ('Func 2', 'Otra',          '||0|0|0|1|1|0|0|0|0|0|0|1|0|0|0|0|0|'),
    ('IA (fuera de horario)', 'Otra', '||0|0|0|0|0|1|0|0|0|1|0|0|0|0|0|0|0|')
  ) e(funcionario, sede, valores) LOOP
    SELECT concat_ws('|', coalesce(hora_inicio::text, ''), coalesce(hora_fin::text, ''), messenger_recibidos, whatsapp_recibidos,
             comentarios_recibidos, tiktok_recibidos, total_recibidos, respuestas_a_entrantes, seguimientos_enviados,
             contactos_a_base_de_datos, recuperacion_de_interesados, total_enviados, conversaciones_respondidas,
             conversaciones_pendientes, interesados_nuevos, interesados_en_seguimiento, interesados_con_intencion,
             derivados_a_asesor, inscripciones_verificadas, coalesce(observaciones, ''))
      INTO obtenido FROM rpt_jornada j
      WHERE j.fecha = '2026-12-10' AND j.funcionario = r.funcionario AND j.sede = r.sede;
    IF obtenido IS DISTINCT FROM r.valores THEN
      RAISE WARNING 'Fila % / %: esperado %, obtenido %', r.funcionario, r.sede, r.valores, obtenido; fallas := fallas + 1;
    END IF;
  END LOOP;
  IF fallas > 0 THEN RAISE EXCEPTION 'Informe diario: % filas no coinciden', fallas; END IF;
  RAISE NOTICE 'Informe diario: las 5 filas coinciden';
END $$;

\echo '42. Cumplimiento de seguimiento (c5 cumplido, c6 no):'
DO $$
BEGIN
  IF (SELECT string_agg(cumplido::text, ',' ORDER BY fecha_programada) FROM rpt_seguimiento_programado
      WHERE funcionario = 'Func 1') IS DISTINCT FROM 'true,false' THEN
    RAISE EXCEPTION 'Seguimiento programado: no coincide';
  END IF;
  RAISE NOTICE 'Seguimiento programado: correcto';
END $$;
