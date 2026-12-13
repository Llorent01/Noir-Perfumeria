-- Noir · Datos extra del perfume: año de lanzamiento, país y clima sugerido
-- TiDB corre UNA instrucción a la vez: ejecuta cada una por separado, con USE noir; al inicio.

ALTER TABLE perfumes ADD COLUMN anio smallint(6) DEFAULT NULL;

ALTER TABLE perfumes ADD COLUMN pais varchar(40) DEFAULT NULL;

ALTER TABLE perfumes ADD COLUMN clima varchar(60) DEFAULT NULL;
