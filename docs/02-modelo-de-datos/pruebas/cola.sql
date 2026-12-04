
SELECT cv.id
FROM crm.conversacion cv
JOIN crm.linea li     ON li.id = cv.linea_id
LEFT JOIN crm.lead ld ON ld.id = cv.lead_id
CROSS JOIN LATERAL (SELECT coalesce(li.sede_id, ld.sede_id) AS sede_id) s
CROSS JOIN LATERAL (
  SELECT s.sede_id IS NULL
      OR EXISTS (SELECT 1 FROM crm.usuario_sede us WHERE us.sede_id = s.sede_id AND us.usuario_id = :operador_id)
      OR NOT EXISTS (SELECT 1 FROM crm.usuario_sede us WHERE us.sede_id = s.sede_id) AS propia
) p
WHERE cv.estado = 'en_cola'
  AND (p.propia OR :desborde)
ORDER BY NOT p.propia, cv.prioridad DESC, cv.abierta_en   -- prioridad: 1 = alta, 0 = normal
LIMIT 1
FOR UPDATE OF cv SKIP LOCKED;
