-- Noir · Reseñas públicas
-- Para una base que YA tiene datos. Es una sola instrucción.

CREATE TABLE IF NOT EXISTS resenas (
  id int(11) NOT NULL AUTO_INCREMENT,
  usuario_id int(11) NOT NULL,
  perfume_id int(11) DEFAULT NULL,
  estrellas tinyint(4) NOT NULL,
  comentario varchar(500) NOT NULL,
  fecha datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (id),
  KEY usuario_id (usuario_id),
  KEY perfume_id (perfume_id),
  CONSTRAINT resenas_ibfk_1 FOREIGN KEY (usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE,
  CONSTRAINT resenas_ibfk_2 FOREIGN KEY (perfume_id) REFERENCES perfumes (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
