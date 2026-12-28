-- Fuente de RN-82 con la identidad del funcionario para el consolidado de P10.
CREATE VIEW crm.rpt_jornada_detalle AS
WITH ev AS (
  -- Mensajes recibidos, por canal
  SELECT (m.creado_en AT TIME ZONE 'America/La_Paz')::date AS fecha,
         fn_operador_conversacion_en(m.conversacion_id, m.creado_en) AS usuario_id,
         NULL::text AS actor, coalesce(li.sede_id, ld.sede_id) AS sede_id,
         CASE li.canal WHEN 'whatsapp' THEN 'rec_whatsapp' WHEN 'messenger' THEN 'rec_messenger'
                       WHEN 'tiktok' THEN 'rec_tiktok' ELSE 'rec_otros' END AS metrica,
         cv.contacto_id AS entidad_id, 1 AS cantidad, NULL::text AS texto
  FROM mensaje m
  JOIN conversacion cv  ON cv.id = m.conversacion_id
  JOIN linea li         ON li.id = cv.linea_id
  LEFT JOIN lead ld     ON ld.id = cv.lead_id
  WHERE m.direccion = 'entrante' AND m.tipo <> 'reaccion'
  UNION ALL
  -- Mensajes enviados en el chat: texto libre = respuesta; plantilla = seguimiento.
  -- La IA y la app se informan en filas propias.
  SELECT (m.creado_en AT TIME ZONE 'America/La_Paz')::date, m.autor_usuario_id,
         CASE m.autor_tipo WHEN 'ia' THEN 'IA (fuera de horario)' WHEN 'app' THEN 'App WhatsApp' END,
         coalesce(li.sede_id, ld.sede_id),
         CASE WHEN m.tipo = 'plantilla' THEN 'env_seguimiento' ELSE 'env_respuesta' END,
         cv.contacto_id, 1, NULL
  FROM mensaje m
  JOIN conversacion cv  ON cv.id = m.conversacion_id
  JOIN linea li         ON li.id = cv.linea_id
  LEFT JOIN lead ld     ON ld.id = cv.lead_id
  WHERE m.direccion = 'saliente' AND m.autor_tipo IN ('operador', 'ia', 'app')
  UNION ALL
  -- Gestiones fuera del chat, según su propósito
  SELECT (g.ocurrida_en AT TIME ZONE 'America/La_Paz')::date, g.usuario_id, NULL, ld.sede_id,
         CASE g.proposito WHEN 'seguimiento' THEN 'env_seguimiento' WHEN 'base_datos' THEN 'env_base'
                          WHEN 'campania' THEN 'env_campania' WHEN 'recuperacion' THEN 'env_recuperacion'
                          ELSE 'env_otros' END,
         g.contacto_id, 1, NULL
  FROM gestion g LEFT JOIN lead ld ON ld.id = g.lead_id
  UNION ALL
  -- Conversaciones pendientes: el último mensaje del día es del prospecto y nadie respondió después
  SELECT u.fecha, fn_operador_conversacion_en(u.conversacion_id, u.ultimo_entrante), NULL, u.sede_id,
         'pendiente', u.contacto_id, 1, NULL
  FROM (
    SELECT cv.id AS conversacion_id, cv.contacto_id, coalesce(li.sede_id, ld.sede_id) AS sede_id,
           (m.creado_en AT TIME ZONE 'America/La_Paz')::date AS fecha,
           max(m.creado_en) FILTER (WHERE m.direccion = 'entrante') AS ultimo_entrante,
           max(m.creado_en) FILTER (WHERE m.direccion = 'saliente' AND m.autor_tipo IN ('operador', 'app')) AS ultima_respuesta
    FROM mensaje m
    JOIN conversacion cv ON cv.id = m.conversacion_id
    JOIN linea li        ON li.id = cv.linea_id
    LEFT JOIN lead ld    ON ld.id = cv.lead_id
    WHERE m.direccion IN ('entrante', 'saliente')
    GROUP BY 1, 2, 3, 4
  ) u
  WHERE u.ultimo_entrante IS NOT NULL AND (u.ultima_respuesta IS NULL OR u.ultima_respuesta < u.ultimo_entrante)
  UNION ALL
  -- Interesados nuevos: primera vez que la persona aparece como lead
  SELECT (ld.creado_en AT TIME ZONE 'America/La_Paz')::date, fn_operador_contacto_en(ld.contacto_id, ld.creado_en),
         NULL, ld.sede_id, 'interesado_nuevo', ld.contacto_id, 1, NULL
  FROM lead ld
  WHERE NOT EXISTS (SELECT 1 FROM lead a WHERE a.contacto_id = ld.contacto_id AND a.creado_en < ld.creado_en)
  UNION ALL
  -- Intención de inscripción
  SELECT (ld.intencion_inscripcion_en AT TIME ZONE 'America/La_Paz')::date,
         fn_operador_contacto_en(ld.contacto_id, ld.intencion_inscripcion_en),
         NULL, ld.sede_id, 'intencion', ld.contacto_id, 1, NULL
  FROM lead ld WHERE ld.intencion_inscripcion_en IS NOT NULL
  UNION ALL
  -- Derivados a asesor (Plataforma)
  SELECT (d.creada_en AT TIME ZONE 'America/La_Paz')::date, d.creada_por, NULL,
         coalesce(ld.sede_id, li.sede_id), 'derivado', d.contacto_id, 1, NULL
  FROM derivacion d
  JOIN conversacion cv ON cv.id = d.conversacion_id
  JOIN linea li        ON li.id = cv.linea_id
  LEFT JOIN lead ld    ON ld.id = d.lead_id
  WHERE d.estado <> 'cancelada'
  UNION ALL
  -- Cada lead inscrito cuenta una vez en la fila, incluso si comparte contacto con otro periodo.
  SELECT (h.creado_en AT TIME ZONE 'America/La_Paz')::date, ld.operador_ultimo_id, NULL, ld.sede_id,
         'inscrito', ld.id, 1, NULL
  FROM lead_etapa_historial h JOIN lead ld ON ld.id = h.lead_id
  WHERE h.etapa_nueva = 'inscrito'
  UNION ALL
  -- Lo que agrega el operador al cerrar la jornada
  SELECT j.fecha, j.usuario_id, NULL, j.sede_id, x.metrica, NULL, x.cantidad, x.texto
  FROM jornada j
  CROSS JOIN LATERAL (VALUES ('rec_comentarios', j.comentarios_recibidos, NULL::text),
                             ('rec_otros', j.otros_recibidos, NULL),
                             ('observacion', 0, j.observaciones)) x(metrica, cantidad, texto)
  WHERE x.cantidad > 0 OR x.texto IS NOT NULL
), filas AS (
  SELECT ev.fecha, ev.usuario_id, coalesce(u.nombre, ev.actor, 'Sin asignar') AS funcionario,
         coalesce(s.nombre, 'Otra') AS sede,
         sum(cantidad) FILTER (WHERE metrica = 'rec_messenger')    AS messenger_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'rec_whatsapp')     AS whatsapp_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'rec_comentarios')  AS comentarios_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'rec_tiktok')       AS tiktok_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'rec_otros')        AS otros_recibidos,
         sum(cantidad) FILTER (WHERE metrica = 'env_respuesta')    AS respuestas_a_entrantes,
         sum(cantidad) FILTER (WHERE metrica = 'env_seguimiento')  AS seguimientos_enviados,
         sum(cantidad) FILTER (WHERE metrica = 'env_base')         AS contactos_a_base_de_datos,
         sum(cantidad) FILTER (WHERE metrica = 'env_campania')     AS mensajes_de_campania,
         sum(cantidad) FILTER (WHERE metrica = 'env_recuperacion') AS recuperacion_de_interesados,
         sum(cantidad) FILTER (WHERE metrica = 'env_otros')        AS otros_enviados,
         count(DISTINCT entidad_id) FILTER (WHERE metrica = 'env_respuesta' AND ev.actor IS NULL) AS conversaciones_respondidas,
         count(DISTINCT entidad_id) FILTER (WHERE metrica = 'pendiente')        AS conversaciones_pendientes,
         count(DISTINCT entidad_id) FILTER (WHERE metrica = 'interesado_nuevo') AS interesados_nuevos,
         count(DISTINCT entidad_id) FILTER (WHERE metrica = 'env_seguimiento' AND ev.actor IS NULL) AS interesados_en_seguimiento,
         count(DISTINCT entidad_id) FILTER (WHERE metrica = 'intencion')        AS interesados_con_intencion,
         count(DISTINCT entidad_id) FILTER (WHERE metrica = 'derivado')         AS derivados_a_asesor,
         count(DISTINCT entidad_id) FILTER (WHERE metrica = 'inscrito')         AS inscripciones_verificadas,
         string_agg(texto, ' | ') FILTER (WHERE metrica = 'observacion')     AS observaciones
  FROM ev
  LEFT JOIN usuario u ON u.id = ev.usuario_id
  LEFT JOIN sede s    ON s.id = ev.sede_id
  GROUP BY ev.fecha, ev.usuario_id, coalesce(u.nombre, ev.actor, 'Sin asignar'), coalesce(s.nombre, 'Otra')
)
SELECT f.fecha, f.funcionario, f.sede,
       (SELECT min(h.desde AT TIME ZONE 'America/La_Paz')::time FROM usuario_estado_historial h
        WHERE h.usuario_id = f.usuario_id AND h.estado = 'disponible'
          AND (h.desde AT TIME ZONE 'America/La_Paz')::date = f.fecha) AS hora_inicio,
       (SELECT max(h.desde AT TIME ZONE 'America/La_Paz')::time FROM usuario_estado_historial h
        WHERE h.usuario_id = f.usuario_id AND h.estado = 'desconectado'
          AND (h.desde AT TIME ZONE 'America/La_Paz')::date = f.fecha) AS hora_fin,
       coalesce(f.messenger_recibidos, 0)   AS messenger_recibidos,
       coalesce(f.whatsapp_recibidos, 0)    AS whatsapp_recibidos,
       coalesce(f.comentarios_recibidos, 0) AS comentarios_recibidos,
       coalesce(f.tiktok_recibidos, 0)      AS tiktok_recibidos,
       coalesce(f.otros_recibidos, 0)       AS otros_recibidos,
       coalesce(f.messenger_recibidos, 0) + coalesce(f.whatsapp_recibidos, 0) + coalesce(f.comentarios_recibidos, 0)
         + coalesce(f.tiktok_recibidos, 0) + coalesce(f.otros_recibidos, 0) AS total_recibidos,
       coalesce(f.respuestas_a_entrantes, 0)      AS respuestas_a_entrantes,
       coalesce(f.seguimientos_enviados, 0)       AS seguimientos_enviados,
       coalesce(f.contactos_a_base_de_datos, 0)   AS contactos_a_base_de_datos,
       coalesce(f.mensajes_de_campania, 0)        AS mensajes_de_campania,
       coalesce(f.recuperacion_de_interesados, 0) AS recuperacion_de_interesados,
       coalesce(f.otros_enviados, 0)              AS otros_enviados,
       coalesce(f.respuestas_a_entrantes, 0) + coalesce(f.seguimientos_enviados, 0) + coalesce(f.contactos_a_base_de_datos, 0)
         + coalesce(f.mensajes_de_campania, 0) + coalesce(f.recuperacion_de_interesados, 0) + coalesce(f.otros_enviados, 0) AS total_enviados,
       f.conversaciones_respondidas, f.conversaciones_pendientes, f.interesados_nuevos, f.interesados_en_seguimiento,
       f.interesados_con_intencion, f.derivados_a_asesor, f.inscripciones_verificadas, f.observaciones,
       f.usuario_id AS funcionario_id
FROM filas f;