-- Noir · Varios socios
-- Para una base que YA tiene datos. Ejecuta una instrucción a la vez, en este orden.

ALTER TABLE usuarios ADD COLUMN socio_id int(11) DEFAULT NULL;

ALTER TABLE perfumes ADD COLUMN socio_id int(11) DEFAULT NULL;

UPDATE perfumes SET socio_id = (SELECT id FROM socio ORDER BY id LIMIT 1) WHERE es_socio = 1;

UPDATE usuarios SET socio_id = (SELECT id FROM socio ORDER BY id LIMIT 1) WHERE rol = 'socio';

ALTER TABLE perfumes DROP COLUMN es_socio;

ALTER TABLE perfumes ADD CONSTRAINT perfumes_ibfk_1 FOREIGN KEY (socio_id) REFERENCES socio (id) ON DELETE SET NULL;

ALTER TABLE usuarios ADD CONSTRAINT usuarios_ibfk_1 FOREIGN KEY (socio_id) REFERENCES socio (id) ON DELETE SET NULL;
