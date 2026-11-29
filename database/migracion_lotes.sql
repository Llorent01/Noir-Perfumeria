-- Noir · Lotes de perfumes
-- Para una base que YA tiene datos. Ejecuta una instrucción a la vez, en este orden, con USE noir; al inicio.

CREATE TABLE IF NOT EXISTS lotes (id int(11) NOT NULL AUTO_INCREMENT, nombre varchar(100) NOT NULL, fecha date NOT NULL, costo int(11) NOT NULL, creado datetime NOT NULL DEFAULT current_timestamp(), PRIMARY KEY (id)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS lote_perfumes (id int(11) NOT NULL AUTO_INCREMENT, lote_id int(11) NOT NULL, perfume_id int(11) NOT NULL, PRIMARY KEY (id), UNIQUE KEY lote_perfume (lote_id, perfume_id), KEY perfume_id (perfume_id), CONSTRAINT lote_perfumes_ibfk_1 FOREIGN KEY (lote_id) REFERENCES lotes (id) ON DELETE CASCADE, CONSTRAINT lote_perfumes_ibfk_2 FOREIGN KEY (perfume_id) REFERENCES perfumes (id) ON DELETE CASCADE) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

ALTER TABLE gastos ADD COLUMN lote_id int(11) DEFAULT NULL;

ALTER TABLE gastos ADD CONSTRAINT gastos_ibfk_2 FOREIGN KEY (lote_id) REFERENCES lotes (id);
