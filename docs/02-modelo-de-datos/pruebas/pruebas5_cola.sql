-- Prueba 40: orden de la cola por sede (consulta 5.2 del modelo, en cola.sql). Usa datos de pruebas1 y pruebas4.
SET search_path = crm, public;
INSERT INTO contacto (nombre, telefono_e164) VALUES ('Cola SC', '+59170000098') RETURNING id AS c2 \gset
SELECT id AS lsc FROM linea WHERE externo_id='P-PN-SC' \gset
SELECT id AS ub1 FROM usuario WHERE email='pb1@x.bo' \gset
SELECT id AS ua1 FROM usuario WHERE email='pa1@x.bo' \gset
INSERT INTO conversacion (contacto_id, linea_id, abierta_en) VALUES (:c2, :lsc, now() - interval '1 hour') RETURNING id AS csc \gset
SELECT cv.id AS cco FROM conversacion cv JOIN linea li ON li.id = cv.linea_id WHERE li.externo_id = 'P-PN-CO' \gset
\echo 'conversación de Santa Cruz (más antigua) =' :csc ', corporativa con lead de Cobija =' :cco
\set operador_id :ub1
\set desborde false
\echo '40a. Op B1 (La Paz), sin desborde: espera una propia (sin sede o de sede sin equipo), nunca la de Santa Cruz =' :csc
\ir cola.sql
\set desborde true
\echo '40b. Op B1, con desborde: sigue primero una propia, aunque la de Santa Cruz es la más antigua'
\ir cola.sql
\set operador_id :ua1
\set desborde false
\echo '40c. Op A1 (Santa Cruz), sin desborde: la de Santa Cruz =' :csc
\ir cola.sql
