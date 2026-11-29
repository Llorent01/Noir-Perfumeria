-- Noir · Retiros de ganancias de los dueños
-- Una sola instrucción, con USE noir; al inicio.

CREATE TABLE IF NOT EXISTS retiros (id int(11) NOT NULL AUTO_INCREMENT, fecha date NOT NULL, dueno tinyint(4) NOT NULL, monto int(11) NOT NULL, nota varchar(255) DEFAULT NULL, usuario_id int(11) DEFAULT NULL, creado datetime NOT NULL DEFAULT current_timestamp(), PRIMARY KEY (id), KEY usuario_id (usuario_id), CONSTRAINT retiros_ibfk_1 FOREIGN KEY (usuario_id) REFERENCES usuarios (id) ON DELETE SET NULL) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
