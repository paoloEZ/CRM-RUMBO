SET search_path TO crm, public;
SELECT id, etapa FROM lead;
\echo '--- 10. Lead perdido sin motivo (debe FALLAR)'
UPDATE lead SET etapa = 'perdido' WHERE contacto_id = 1;
\echo '--- 11. Lead inscrito sin registro de inscrito (debe FALLAR)'
UPDATE lead SET etapa = 'inscrito' WHERE contacto_id = 1;
\echo '--- 12. Lead inscrito vinculado (debe funcionar)'
UPDATE lead SET etapa = 'inscrito', inscrito_id = 1 WHERE contacto_id = 1;
\echo '--- 12b. Inscrito con estado automatico pero sin contacto (debe FALLAR)'
INSERT INTO inscrito (periodo_id, ci, nombre_completo, nombre_normalizado, importacion_id, estado_cruce) VALUES (1, '999', 'X', 'x', 1, 'automatico');
\echo '--- 12c. Perdido con motivo (en otro contacto, debe funcionar)'
INSERT INTO contacto (telefono_e164) VALUES ('+59170000002');
INSERT INTO lead (contacto_id, periodo_id, etapa, motivo_perdida_id) VALUES (2, 1, 'perdido', 1);
SELECT periodo, etapa, carrera, sede, rango_edad, inscrito, motivo_perdida FROM rpt_lead ORDER BY lead_id;
