-- Noir · Rol de socio (solo lectura)
-- Para una base que YA tiene datos.

ALTER TABLE usuarios MODIFY rol enum('cliente','admin','socio') NOT NULL DEFAULT 'cliente';
