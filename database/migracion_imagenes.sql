-- Guarda las fotos de los perfumes dentro de la base de datos.
-- Ejecútalo UNA sola vez sobre la base que ya tienes (Aiven o XAMPP). No borra nada.
-- Si dice "Duplicate column name", ya estaba aplicado.

ALTER TABLE `perfumes`
  ADD COLUMN `imagen_tipo` varchar(10) DEFAULT NULL,
  ADD COLUMN `imagen_datos` mediumblob DEFAULT NULL;
