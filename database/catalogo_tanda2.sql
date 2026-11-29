-- Noir · Catálogo, tanda 2 (5 perfumes)
-- Ejecuta UN bloque a la vez: selecciona todo el bloque y pulsa Run.

-- ===== BLOQUE 1: perfumes =====
INSERT INTO perfumes (nombre, marca, genero, familia, familia_tag, notas, descripcion, imagen, mas_vendido, disponible) VALUES
('Born in Roma Intense', 'Valentino', 'Hombre', 'Aromático Vainilla', 'Aromática', 'Notas principales: vainilla, vetiver y lavandín.', 'Vainilla sin azúcar con un fondo de vetiver y lavandín. Elegante y masculino.', NULL, 0, 1),
('Le Beau', 'Jean Paul Gaultier', 'Hombre', 'Amaderado Cítrico Tropical', 'Amaderada', 'Notas principales: bergamota, acorde de madera de coco y haba tonka.', 'Coco cremoso con bergamota y haba tonka. Fresco, tropical y muy sensual.', NULL, 0, 1),
('Berry on Top', 'Lattafa', 'Unisex', 'Floral Frutal Gourmand', 'Dulce', 'Salida: fresa, crema chantilly. Corazón: azúcar cocido, mermelada de fresa, flores blancas. Fondo: almizcle, vainilla.', 'Fresa con crema y vainilla. Muy dulce y golosa.', NULL, 0, 1),
('Amber Oud Dubai Night', 'Al Haramain', 'Unisex', 'Oriental Amaderado', 'Oriental', 'Salida: bergamota, elemí, azafrán. Corazón: oud, rosa búlgara, lirio de los valles. Fondo: ámbar, musgo de roble, haba tonka, almizcle blanco.', 'Oud y ámbar con azafrán y rosa. Intenso, elegante y de noche.', NULL, 0, 1),
('Hawas for Him', 'Rasasi', 'Hombre', 'Frutal Especiado', 'Fresca', 'Salida: bergamota, manzana, limón, canela. Corazón: azahar, cardamomo, ciruela. Fondo: pachulí, ámbar gris, madera flotante, almizcle.', 'Fresco y frutal con un toque especiado. Para el día a día y el calor.', NULL, 0, 1);

-- ===== BLOQUE 2: tamaños (5 ML, 10 ML y el frasco completo) =====
INSERT INTO tamanos (perfume_id, ml, precio) VALUES
((SELECT id FROM perfumes WHERE nombre='Born in Roma Intense' AND marca='Valentino'), 5, 25000),
((SELECT id FROM perfumes WHERE nombre='Born in Roma Intense' AND marca='Valentino'), 10, 45000),
((SELECT id FROM perfumes WHERE nombre='Born in Roma Intense' AND marca='Valentino'), 100, 580000),
((SELECT id FROM perfumes WHERE nombre='Le Beau' AND marca='Jean Paul Gaultier'), 5, 25000),
((SELECT id FROM perfumes WHERE nombre='Le Beau' AND marca='Jean Paul Gaultier'), 10, 45000),
((SELECT id FROM perfumes WHERE nombre='Le Beau' AND marca='Jean Paul Gaultier'), 75, 450000),
((SELECT id FROM perfumes WHERE nombre='Berry on Top' AND marca='Lattafa'), 5, 25000),
((SELECT id FROM perfumes WHERE nombre='Berry on Top' AND marca='Lattafa'), 10, 45000),
((SELECT id FROM perfumes WHERE nombre='Berry on Top' AND marca='Lattafa'), 75, 260000),
((SELECT id FROM perfumes WHERE nombre='Amber Oud Dubai Night' AND marca='Al Haramain'), 5, 25000),
((SELECT id FROM perfumes WHERE nombre='Amber Oud Dubai Night' AND marca='Al Haramain'), 10, 45000),
((SELECT id FROM perfumes WHERE nombre='Amber Oud Dubai Night' AND marca='Al Haramain'), 75, 330000),
((SELECT id FROM perfumes WHERE nombre='Hawas for Him' AND marca='Rasasi'), 5, 25000),
((SELECT id FROM perfumes WHERE nombre='Hawas for Him' AND marca='Rasasi'), 10, 45000),
((SELECT id FROM perfumes WHERE nombre='Hawas for Him' AND marca='Rasasi'), 100, 230000);
