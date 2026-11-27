-- ETAPA 1: ventas con descuento, "otro perfume" e inventario con costos.
-- Hazlo con COPIA DE SEGURIDAD y ejecútalo UNA sola vez sobre la base que ya tienes.
-- No borra datos. Si dice "Duplicate column name", esa parte ya estaba aplicada.

-- 1) Descuentos: las ventas viejas quedan con subtotal = total y descuento 0
ALTER TABLE `pedidos`
  ADD COLUMN `subtotal` int(11) NOT NULL DEFAULT 0,
  ADD COLUMN `descuento` int(11) NOT NULL DEFAULT 0,
  ADD COLUMN `descuento_porcentaje` tinyint(4) DEFAULT NULL;

UPDATE `pedidos` SET `subtotal` = `total`;

-- 2) "Otro perfume", costo y ML vendidos sin inventario
ALTER TABLE `detalle_pedido`
  MODIFY `perfume_id` int(11) DEFAULT NULL,
  ADD COLUMN `perfume_otro` varchar(100) DEFAULT NULL,
  ADD COLUMN `marca_otro` varchar(60) DEFAULT NULL,
  ADD COLUMN `costo` int(11) NOT NULL DEFAULT 0,
  ADD COLUMN `ml_sin_stock` int(11) NOT NULL DEFAULT 0;

-- 3) Inventario: compras (lotes) y de qué lote salió cada venta
CREATE TABLE IF NOT EXISTS `compras` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `perfume_id` int(11) NOT NULL,
  `fecha` date NOT NULL,
  `ml_comprados` int(11) NOT NULL,
  `ml_restantes` int(11) NOT NULL,
  `costo_total` int(11) NOT NULL,
  `nota` varchar(255) DEFAULT NULL,
  `creado` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  KEY `perfume_id` (`perfume_id`),
  CONSTRAINT `compras_ibfk_1` FOREIGN KEY (`perfume_id`) REFERENCES `perfumes` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `venta_lotes` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `detalle_id` int(11) NOT NULL,
  `compra_id` int(11) NOT NULL,
  `ml` int(11) NOT NULL,
  `costo` int(11) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `detalle_id` (`detalle_id`),
  KEY `compra_id` (`compra_id`),
  CONSTRAINT `venta_lotes_ibfk_1` FOREIGN KEY (`detalle_id`) REFERENCES `detalle_pedido` (`id`) ON DELETE CASCADE,
  CONSTRAINT `venta_lotes_ibfk_2` FOREIGN KEY (`compra_id`) REFERENCES `compras` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
