-- ============================================================
-- Noir · Esquema completo de la base de datos (MySQL / MariaDB)
-- Debe mantenerse igual a app/models.py (hay una prueba que lo revisa).
--
-- Para una base NUEVA: importa este archivo en phpMyAdmin.
-- Para una base que YA tiene datos: usa database/migracion.sql.
-- ============================================================

CREATE DATABASE IF NOT EXISTS `noir` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE `noir`;

CREATE TABLE IF NOT EXISTS `socio` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `capital` int(11) NOT NULL,
  `porcentaje` tinyint(4) NOT NULL DEFAULT 50,
  `creado` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `usuarios` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `correo` varchar(120) NOT NULL,
  `contrasena` varchar(255) NOT NULL,
  `rol` enum('cliente','admin','socio') NOT NULL DEFAULT 'cliente',
  `estado` tinyint(4) NOT NULL DEFAULT 1,
  `fecha_registro` datetime NOT NULL DEFAULT current_timestamp(),
  `socio_id` int(11) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `correo` (`correo`),
  KEY `socio_id` (`socio_id`),
  CONSTRAINT `usuarios_ibfk_1` FOREIGN KEY (`socio_id`) REFERENCES `socio` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `perfumes` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `marca` varchar(80) NOT NULL,
  `genero` varchar(20) NOT NULL,
  `familia` varchar(80) NOT NULL,
  `familia_tag` varchar(40) NOT NULL,
  `notas` text DEFAULT NULL,
  `descripcion` text DEFAULT NULL,
  `imagen` varchar(255) DEFAULT NULL,
  `mas_vendido` tinyint(4) NOT NULL DEFAULT 0,
  `disponible` tinyint(4) NOT NULL DEFAULT 1,
  `imagen_tipo` varchar(10) DEFAULT NULL,
  `imagen_datos` mediumblob DEFAULT NULL,
  `socio_id` int(11) DEFAULT NULL,
  `precio_oferta` int(11) DEFAULT NULL,
  `etiqueta_oferta` varchar(40) DEFAULT NULL,
  `tipo` varchar(12) NOT NULL DEFAULT 'arabe',
  `anio` smallint(6) DEFAULT NULL,
  `pais` varchar(40) DEFAULT NULL,
  `clima` varchar(60) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `socio_id` (`socio_id`),
  CONSTRAINT `perfumes_ibfk_1` FOREIGN KEY (`socio_id`) REFERENCES `socio` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `tamanos` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `perfume_id` int(11) NOT NULL,
  `ml` int(11) NOT NULL,
  `precio` int(11) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `perfume_id` (`perfume_id`,`ml`),
  CONSTRAINT `tamanos_ibfk_1` FOREIGN KEY (`perfume_id`) REFERENCES `perfumes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `notas` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(40) NOT NULL,
  `clave` varchar(40) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `clave` (`clave`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `perfume_notas` (
  `perfume_id` int(11) NOT NULL,
  `nota_id` int(11) NOT NULL,
  `nivel` varchar(10) NOT NULL,
  `orden` smallint(6) NOT NULL DEFAULT 0,
  PRIMARY KEY (`perfume_id`,`nota_id`),
  KEY `nota_id` (`nota_id`),
  CONSTRAINT `perfume_notas_ibfk_1` FOREIGN KEY (`perfume_id`) REFERENCES `perfumes` (`id`) ON DELETE CASCADE,
  CONSTRAINT `perfume_notas_ibfk_2` FOREIGN KEY (`nota_id`) REFERENCES `notas` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `promos` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(60) NOT NULL,
  `ml` smallint(6) NOT NULL,
  `precio` int(11) NOT NULL,
  `activa` smallint(6) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `promo_reglas` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `promo_id` int(11) NOT NULL,
  `tipo` varchar(12) NOT NULL,
  `cantidad` smallint(6) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `promo_id` (`promo_id`),
  CONSTRAINT `promo_reglas_ibfk_1` FOREIGN KEY (`promo_id`) REFERENCES `promos` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `pedidos` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `usuario_id` int(11) DEFAULT NULL,
  `cliente_nombre` varchar(100) NOT NULL,
  `fecha` datetime NOT NULL DEFAULT current_timestamp(),
  `total` int(11) NOT NULL,
  `estado` varchar(20) NOT NULL DEFAULT 'registrado',
  `subtotal` int(11) NOT NULL DEFAULT 0,
  `descuento` int(11) NOT NULL DEFAULT 0,
  `descuento_porcentaje` tinyint(4) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `usuario_id` (`usuario_id`),
  CONSTRAINT `pedidos_ibfk_1` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `detalle_pedido` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `pedido_id` int(11) NOT NULL,
  `perfume_id` int(11) DEFAULT NULL,
  `ml` int(11) NOT NULL,
  `cantidad` int(11) NOT NULL,
  `precio` int(11) NOT NULL,
  `perfume_otro` varchar(100) DEFAULT NULL,
  `marca_otro` varchar(60) DEFAULT NULL,
  `costo` int(11) NOT NULL DEFAULT 0,
  `ml_sin_stock` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `pedido_id` (`pedido_id`),
  KEY `detalle_pedido_ibfk_2` (`perfume_id`),
  CONSTRAINT `detalle_pedido_ibfk_1` FOREIGN KEY (`pedido_id`) REFERENCES `pedidos` (`id`) ON DELETE CASCADE,
  CONSTRAINT `detalle_pedido_ibfk_2` FOREIGN KEY (`perfume_id`) REFERENCES `perfumes` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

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

CREATE TABLE IF NOT EXISTS `abonos` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `pedido_id` int(11) NOT NULL,
  `monto` int(11) NOT NULL,
  `fecha` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  KEY `pedido_id` (`pedido_id`),
  CONSTRAINT `abonos_ibfk_1` FOREIGN KEY (`pedido_id`) REFERENCES `pedidos` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `lotes` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `fecha` date NOT NULL,
  `costo` int(11) NOT NULL,
  `creado` datetime NOT NULL DEFAULT current_timestamp(),
  `interes` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `creditos` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `pedido_id` int(11) NOT NULL,
  `costo` int(11) NOT NULL,
  `envio` int(11) NOT NULL DEFAULT 0,
  `interes` int(11) NOT NULL DEFAULT 0,
  `fuente` varchar(10) NOT NULL DEFAULT 'noir',
  `nota` varchar(255) DEFAULT NULL,
  `creado` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  UNIQUE KEY `pedido_id` (`pedido_id`),
  CONSTRAINT `creditos_ibfk_1` FOREIGN KEY (`pedido_id`) REFERENCES `pedidos` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `gastos` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `fecha` date NOT NULL,
  `concepto` varchar(120) NOT NULL,
  `categoria` varchar(40) NOT NULL,
  `monto` int(11) NOT NULL,
  `nota` varchar(255) DEFAULT NULL,
  `usuario_id` int(11) DEFAULT NULL,
  `creado` datetime NOT NULL DEFAULT current_timestamp(),
  `lote_id` int(11) DEFAULT NULL,
  `credito_id` int(11) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `fecha` (`fecha`),
  KEY `usuario_id` (`usuario_id`),
  KEY `lote_id` (`lote_id`),
  KEY `credito_id` (`credito_id`),
  CONSTRAINT `gastos_ibfk_1` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL,
  CONSTRAINT `gastos_ibfk_2` FOREIGN KEY (`lote_id`) REFERENCES `lotes` (`id`),
  CONSTRAINT `gastos_ibfk_3` FOREIGN KEY (`credito_id`) REFERENCES `creditos` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `resenas` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `usuario_id` int(11) NOT NULL,
  `perfume_id` int(11) DEFAULT NULL,
  `estrellas` tinyint(4) NOT NULL,
  `comentario` varchar(500) NOT NULL,
  `fecha` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  KEY `usuario_id` (`usuario_id`),
  KEY `perfume_id` (`perfume_id`),
  CONSTRAINT `resenas_ibfk_1` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`) ON DELETE CASCADE,
  CONSTRAINT `resenas_ibfk_2` FOREIGN KEY (`perfume_id`) REFERENCES `perfumes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `lote_perfumes` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `lote_id` int(11) NOT NULL,
  `perfume_id` int(11) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `lote_perfume` (`lote_id`,`perfume_id`),
  KEY `perfume_id` (`perfume_id`),
  CONSTRAINT `lote_perfumes_ibfk_1` FOREIGN KEY (`lote_id`) REFERENCES `lotes` (`id`) ON DELETE CASCADE,
  CONSTRAINT `lote_perfumes_ibfk_2` FOREIGN KEY (`perfume_id`) REFERENCES `perfumes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS `retiros` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `fecha` date NOT NULL,
  `dueno` tinyint(4) NOT NULL,
  `monto` int(11) NOT NULL,
  `nota` varchar(255) DEFAULT NULL,
  `usuario_id` int(11) DEFAULT NULL,
  `creado` datetime NOT NULL DEFAULT current_timestamp(),
  PRIMARY KEY (`id`),
  KEY `usuario_id` (`usuario_id`),
  CONSTRAINT `retiros_ibfk_1` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
