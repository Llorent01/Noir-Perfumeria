-- Noir · Promociones de decants (combos) y tipo de perfume
-- TiDB corre UNA instrucción a la vez: ejecuta cada una por separado, con USE noir; al inicio.

ALTER TABLE perfumes ADD COLUMN tipo varchar(12) NOT NULL DEFAULT 'arabe';

CREATE TABLE IF NOT EXISTS promos (id int(11) NOT NULL AUTO_INCREMENT, nombre varchar(60) NOT NULL, ml smallint(6) NOT NULL, precio int(11) NOT NULL, activa smallint(6) NOT NULL DEFAULT 1, PRIMARY KEY (id));

CREATE TABLE IF NOT EXISTS promo_reglas (id int(11) NOT NULL AUTO_INCREMENT, promo_id int(11) NOT NULL, tipo varchar(12) NOT NULL, cantidad smallint(6) NOT NULL, PRIMARY KEY (id), KEY promo_id (promo_id), CONSTRAINT promo_reglas_ibfk_1 FOREIGN KEY (promo_id) REFERENCES promos (id) ON DELETE CASCADE);
