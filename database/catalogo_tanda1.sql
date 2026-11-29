-- Noir · Catálogo, tanda 1 (13 perfumes)
-- BLOQUE 1: perfumes. Ejecútalo primero y espera a que termine.
USE noir;

INSERT INTO perfumes (nombre, marca, genero, familia, familia_tag, notas, descripcion, imagen, mas_vendido, disponible) VALUES
('9PM Night Out', 'Afnan', 'Unisex', 'Gourmand Amaderado', 'Dulce', 'Salida: pitahaya, coñac, lavanda, manzana, bergamota. Corazón: toffee, gamuza, cardamomo, cedro. Fondo: haba tonka, Akigalawood, Ambrofix, pachulí.', 'Dulce y licoroso, con un fondo cremoso de tonka. Ideal para salidas de noche.', 'img/Perfume 100ml/Night out.jpg', 0, 1),
('9 AM Dive', 'Afnan', 'Unisex', 'Aromático Fresco', 'Fresca', 'Salida: grosella negra, limón, menta, pimienta rosa. Corazón: manzana, cedro, incienso. Fondo: jengibre, jazmín, sándalo, pachulí.', 'Fresco, verde y aromático. Pensado para el día a día y el clima cálido.', 'img/Perfume 100ml/9am dive.jpg', 0, 1),
('Club de Nuit Intense Man', 'Armaf', 'Hombre', 'Cítrico Frutal Ahumado', 'Cítrica', 'Salida: limón, piña, bergamota, grosella negra, manzana. Corazón: abedul, jazmín, rosa. Fondo: almizcle, ámbar gris, pachulí, vainilla.', 'Frutal y cítrico con un toque ahumado y una base amaderada cálida.', 'img/Perfume 100ml/Intense man.jpg', 0, 1),
('Khamrah Dukhan', 'Lattafa', 'Unisex', 'Ámbar Especiado Ahumado', 'Oriental', 'Salida: mandarina, pimienta de Jamaica, especias ahumadas. Corazón: cisto, azahar, incienso, pachulí. Fondo: tabaco, ámbar, haba tonka, benjuí, praliné.', 'Cálido, especiado y ahumado, con tabaco y un fondo dulce de praliné.', 'img/Perfume 100ml/Khamrah dukhan.jpg', 0, 1),
('9PM', 'Afnan', 'Hombre', 'Ámbar Vainilla Especiado', 'Dulce', 'Salida: bergamota, lavanda, canela, manzana. Corazón: lirio de los valles, azahar. Fondo: pachulí, ámbar, vainilla, haba tonka.', 'Dulce y cálido, con canela, vainilla y ámbar. Muy de noche.', 'img/Perfume 100ml/9pm.jpg', 0, 1),
('Liquid Brun', 'French Avenue', 'Unisex', 'Ámbar Vainilla Especiado', 'Dulce', 'Salida: canela, azahar, cardamomo, bergamota. Corazón: vainilla bourbon, elemí. Fondo: praliné, ambroxan, almizcle, madera de guayaco.', 'Dulce y especiado, con vainilla bourbon y praliné.', NULL, 0, 1),
('You Are My Fire', 'Zakat', 'Unisex', 'Frutal Gourmand', 'Dulce', 'Salida: mora, fresa. Corazón: frambuesa. Fondo: haba tonka, vainilla negra.', 'Frutos rojos dulces sobre un fondo cremoso de vainilla negra y tonka.', NULL, 0, 1),
('Odyssey Aqua', 'Armaf', 'Hombre', 'Aromático Acuático Verde', 'Fresca', 'Salida: naranja, toronja, artemisa. Corazón: menta, lavanda. Fondo: ambroxan, pachulí, ciprés.', 'Fresco, verde y limpio. Para uso diario y clima cálido.', NULL, 0, 1),
('Yara', 'Lattafa', 'Mujer', 'Gourmand Floral Frutal', 'Dulce', 'Salida: orquídea, heliotropo, mandarina. Corazón: acorde gourmand, frutas tropicales. Fondo: vainilla, almizcle, sándalo.', 'Dulce, cremoso y empolvado, con frutas tropicales y vainilla.', NULL, 0, 1),
('Marwa', 'Arabiyat Prestige', 'Unisex', 'Ámbar Especiado Fresco', 'Oriental', 'Salida: bergamota de Calabria, limón, naranja siciliana. Corazón: jengibre, canela de Ceilán, neroli. Fondo: ambroxan, madera de guayaco, olíbano, té negro.', 'Ámbar fresco con especias, cítricos y té negro.', NULL, 0, 1),
('Eclaire', 'Lattafa', 'Unisex', 'Gourmand Caramelo', 'Dulce', 'Salida: caramelo, leche, azúcar. Corazón: miel, flores blancas. Fondo: almizcle, praliné, vainilla.', 'Gourmand muy dulce, con caramelo, miel y vainilla.', NULL, 0, 1),
('Odyssey Mega', 'Armaf', 'Hombre', 'Cítrico Aromático Amaderado', 'Cítrica', 'Salida: limón, bergamota, naranja, jengibre, menta. Corazón: piña, salvia, enebro, geranio. Fondo: almizcle, cedro, haba tonka, vetiver.', 'Cítrico y aromático, con un fondo amaderado y especiado fresco.', NULL, 0, 1),
('Nitro Red Intensely', 'Dumont', 'Unisex', 'Frutal Amaderado Oriental', 'Amaderada', 'Salida: bergamota, durazno, manzana, sandía. Corazón: cedro, muguet, boisambre, sal marina. Fondo: sándalo, pachulí, ámbar, musgo.', 'Frutal y fresco con una base de maderas y ámbar.', NULL, 0, 1);

-- BLOQUE 2: tamaños. Ejecútalo después del bloque 1, una sola vez.
USE noir;

INSERT INTO tamanos (perfume_id, ml, precio)
SELECT id, 5, 25000 FROM perfumes WHERE (nombre='9PM Night Out' AND marca='Afnan') OR (nombre='9 AM Dive' AND marca='Afnan') OR (nombre='Club de Nuit Intense Man' AND marca='Armaf') OR (nombre='Khamrah Dukhan' AND marca='Lattafa') OR (nombre='9PM' AND marca='Afnan') OR (nombre='Liquid Brun' AND marca='French Avenue') OR (nombre='You Are My Fire' AND marca='Zakat') OR (nombre='Odyssey Aqua' AND marca='Armaf') OR (nombre='Yara' AND marca='Lattafa') OR (nombre='Marwa' AND marca='Arabiyat Prestige') OR (nombre='Eclaire' AND marca='Lattafa') OR (nombre='Odyssey Mega' AND marca='Armaf') OR (nombre='Nitro Red Intensely' AND marca='Dumont');

INSERT INTO tamanos (perfume_id, ml, precio)
SELECT id, 10, 45000 FROM perfumes WHERE (nombre='9PM Night Out' AND marca='Afnan') OR (nombre='9 AM Dive' AND marca='Afnan') OR (nombre='Club de Nuit Intense Man' AND marca='Armaf') OR (nombre='Khamrah Dukhan' AND marca='Lattafa') OR (nombre='9PM' AND marca='Afnan') OR (nombre='Liquid Brun' AND marca='French Avenue') OR (nombre='You Are My Fire' AND marca='Zakat') OR (nombre='Odyssey Aqua' AND marca='Armaf') OR (nombre='Yara' AND marca='Lattafa') OR (nombre='Marwa' AND marca='Arabiyat Prestige') OR (nombre='Eclaire' AND marca='Lattafa') OR (nombre='Odyssey Mega' AND marca='Armaf') OR (nombre='Nitro Red Intensely' AND marca='Dumont');

INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 310000 FROM perfumes WHERE nombre='9PM Night Out' AND marca='Afnan';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 230000 FROM perfumes WHERE nombre='9 AM Dive' AND marca='Afnan';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 200000 FROM perfumes WHERE nombre='Club de Nuit Intense Man' AND marca='Armaf';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 220000 FROM perfumes WHERE nombre='Khamrah Dukhan' AND marca='Lattafa';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 220000 FROM perfumes WHERE nombre='9PM' AND marca='Afnan';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 280000 FROM perfumes WHERE nombre='Liquid Brun' AND marca='French Avenue';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 220000 FROM perfumes WHERE nombre='You Are My Fire' AND marca='Zakat';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 230000 FROM perfumes WHERE nombre='Odyssey Aqua' AND marca='Armaf';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 210000 FROM perfumes WHERE nombre='Yara' AND marca='Lattafa';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 270000 FROM perfumes WHERE nombre='Marwa' AND marca='Arabiyat Prestige';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 210000 FROM perfumes WHERE nombre='Eclaire' AND marca='Lattafa';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 200000 FROM perfumes WHERE nombre='Odyssey Mega' AND marca='Armaf';
INSERT INTO tamanos (perfume_id, ml, precio) SELECT id, 100, 240000 FROM perfumes WHERE nombre='Nitro Red Intensely' AND marca='Dumont';
