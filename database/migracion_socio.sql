-- Noir · Socio inversionista
-- Para una base que YA tiene datos. Ejecuta una instrucción a la vez.

ALTER TABLE perfumes ADD COLUMN es_socio tinyint(4) NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS socio (
  id int(11) NOT NULL AUTO_INCREMENT,
  nombre varchar(100) NOT NULL,
  capital int(11) NOT NULL,
  porcentaje tinyint(4) NOT NULL DEFAULT 50,
  creado datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
