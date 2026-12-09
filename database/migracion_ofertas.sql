-- Noir · Oferta del frasco completo (precio tachado + etiqueta)
-- TiDB corre UNA instrucción a la vez: ejecuta cada una por separado, con USE noir; al inicio.

ALTER TABLE perfumes ADD COLUMN precio_oferta int(11) DEFAULT NULL;

ALTER TABLE perfumes ADD COLUMN etiqueta_oferta varchar(40) DEFAULT NULL;
