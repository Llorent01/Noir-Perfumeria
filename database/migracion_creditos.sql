-- Noir · Créditos de clientes (perfumes completos vendidos en cuotas)
-- TiDB corre UNA instrucción a la vez: ejecuta cada una por separado, en este orden, con USE noir; al inicio.

CREATE TABLE IF NOT EXISTS creditos (id int(11) NOT NULL AUTO_INCREMENT, pedido_id int(11) NOT NULL, costo int(11) NOT NULL, envio int(11) NOT NULL DEFAULT 0, interes int(11) NOT NULL DEFAULT 0, fuente varchar(10) NOT NULL DEFAULT 'noir', nota varchar(255) DEFAULT NULL, creado datetime NOT NULL DEFAULT current_timestamp(), PRIMARY KEY (id), UNIQUE KEY pedido_id (pedido_id), CONSTRAINT creditos_ibfk_1 FOREIGN KEY (pedido_id) REFERENCES pedidos (id) ON DELETE CASCADE) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

ALTER TABLE gastos ADD COLUMN credito_id int(11) DEFAULT NULL;

ALTER TABLE gastos ADD KEY credito_id (credito_id);

ALTER TABLE gastos ADD CONSTRAINT gastos_ibfk_3 FOREIGN KEY (credito_id) REFERENCES creditos (id) ON DELETE CASCADE;
