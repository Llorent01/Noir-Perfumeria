-- Noir · Intereses de los lotes
-- Una sola instrucción, con USE noir; al inicio.

ALTER TABLE lotes ADD COLUMN interes int(11) NOT NULL DEFAULT 0;
