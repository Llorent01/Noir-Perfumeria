-- Noir · Pirámide olfativa (notas de salida, corazón y base)
-- TiDB corre UNA instrucción a la vez: ejecuta cada una por separado, en este orden, con USE noir; al inicio.

CREATE TABLE IF NOT EXISTS notas (id int(11) NOT NULL AUTO_INCREMENT, nombre varchar(40) NOT NULL, clave varchar(40) NOT NULL, PRIMARY KEY (id), UNIQUE KEY clave (clave)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS perfume_notas (perfume_id int(11) NOT NULL, nota_id int(11) NOT NULL, nivel varchar(10) NOT NULL, orden smallint(6) NOT NULL DEFAULT 0, PRIMARY KEY (perfume_id, nota_id), KEY nota_id (nota_id), CONSTRAINT perfume_notas_ibfk_1 FOREIGN KEY (perfume_id) REFERENCES perfumes (id) ON DELETE CASCADE, CONSTRAINT perfume_notas_ibfk_2 FOREIGN KEY (nota_id) REFERENCES notas (id) ON DELETE CASCADE) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
