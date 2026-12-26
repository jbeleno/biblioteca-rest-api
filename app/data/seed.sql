-- Datos de ejemplo: 25 autores, 96 libros y dos ejemplares de cada uno.
-- Cargar una sola vez, después de `alembic upgrade head`.
-- Los ISBN son inventados: tienen 13 dígitos, pero no siempre un dígito de control correcto.
BEGIN;

CREATE TEMP TABLE autores_ejemplo (n int, nombre text) ON COMMIT DROP;
INSERT INTO autores_ejemplo VALUES
(1, 'Gabriel García Márquez'),
(2, 'Mario Vargas Llosa'),
(3, 'Isabel Allende'),
(4, 'Jorge Luis Borges'),
(5, 'Julio Cortázar'),
(6, 'Pablo Neruda'),
(7, 'Octavio Paz'),
(8, 'Carlos Fuentes'),
(9, 'Ernest Hemingway'),
(10, 'George Orwell'),
(11, 'Jane Austen'),
(12, 'Virginia Woolf'),
(13, 'Fyodor Dostoevsky'),
(14, 'Leo Tolstoy'),
(15, 'Franz Kafka'),
(16, 'Albert Camus'),
(17, 'Jean-Paul Sartre'),
(18, 'Haruki Murakami'),
(19, 'J.K. Rowling'),
(20, 'Stephen King'),
(21, 'Agatha Christie'),
(22, 'Arthur Conan Doyle'),
(23, 'Edgar Allan Poe'),
(24, 'Mark Twain'),
(25, 'Charles Dickens');

CREATE TEMP TABLE libros_ejemplo (titulo text, isbn text, ano int, n int) ON COMMIT DROP;
INSERT INTO libros_ejemplo VALUES
-- Gabriel García Márquez (ID 1)
('Cien años de soledad', '9788437604947', 1967, 1),
('El amor en los tiempos del cólera', '9788437604948', 1985, 1),
('Crónica de una muerte anunciada', '9788437604949', 1981, 1),
('El otoño del patriarca', '9788437604950', 1975, 1),
('El general en su laberinto', '9788437604951', 1989, 1),

-- Mario Vargas Llosa (ID 2)
('La ciudad y los perros', '9788437604952', 1963, 2),
('La casa verde', '9788437604953', 1966, 2),
('Conversación en La Catedral', '9788437604954', 1969, 2),
('La fiesta del chivo', '9788437604955', 2000, 2),
('El sueño del celta', '9788437604956', 2010, 2),

-- Isabel Allende (ID 3)
('La casa de los espíritus', '9788437604957', 1982, 3),
('Eva Luna', '9788437604958', 1987, 3),
('Hija de la fortuna', '9788437604959', 1999, 3),
('Inés del alma mía', '9788437604960', 2006, 3),

-- Jorge Luis Borges (ID 4)
('Ficciones', '9788437604961', 1944, 4),
('El Aleph', '9788437604962', 1949, 4),
('El libro de arena', '9788437604963', 1975, 4),
('Historia universal de la infamia', '9788437604964', 1935, 4),

-- Julio Cortázar (ID 5)
('Rayuela', '9788437604965', 1963, 5),
('Bestiario', '9788437604966', 1951, 5),
('Final del juego', '9788437604967', 1956, 5),
('62 Modelo para armar', '9788437604968', 1968, 5),

-- Pablo Neruda (ID 6)
('Veinte poemas de amor y una canción desesperada', '9788437604969', 1924, 6),
('Residencia en la tierra', '9788437604970', 1933, 6),
('Canto general', '9788437604971', 1950, 6),

-- Octavio Paz (ID 7)
('El laberinto de la soledad', '9788437604972', 1950, 7),
('Piedra de sol', '9788437604973', 1957, 7),

-- Carlos Fuentes (ID 8)
('La región más transparente', '9788437604974', 1958, 8),
('La muerte de Artemio Cruz', '9788437604975', 1962, 8),
('Aura', '9788437604976', 1962, 8),

-- Ernest Hemingway (ID 9)
('El viejo y el mar', '9788437604977', 1952, 9),
('Por quién doblan las campanas', '9788437604978', 1940, 9),
('Adiós a las armas', '9788437604979', 1929, 9),
('Fiesta', '9788437604980', 1926, 9),

-- George Orwell (ID 10)
('1984', '9788437604981', 1949, 10),
('Rebelión en la granja', '9788437604982', 1945, 10),
('Homenaje a Cataluña', '9788437604983', 1938, 10),

-- Jane Austen (ID 11)
('Orgullo y prejuicio', '9788437604984', 1813, 11),
('Emma', '9788437604985', 1815, 11),
('Sentido y sensibilidad', '9788437604986', 1811, 11),
('Persuasión', '9788437604987', 1817, 11),

-- Virginia Woolf (ID 12)
('Mrs. Dalloway', '9788437604988', 1925, 12),
('Al faro', '9788437604989', 1927, 12),
('Orlando', '9788437604990', 1928, 12),
('Las olas', '9788437604991', 1931, 12),

-- Fyodor Dostoevsky (ID 13)
('Crimen y castigo', '9788437604992', 1866, 13),
('Los hermanos Karamazov', '9788437604993', 1880, 13),
('El idiota', '9788437604994', 1869, 13),
('Memorias del subsuelo', '9788437604995', 1864, 13),

-- Leo Tolstoy (ID 14)
('Guerra y paz', '9788437604996', 1869, 14),
('Ana Karenina', '9788437604997', 1877, 14),
('La muerte de Iván Ilich', '9788437604998', 1886, 14),

-- Franz Kafka (ID 15)
('La metamorfosis', '9788437604999', 1915, 15),
('El proceso', '9788437605000', 1925, 15),
('El castillo', '9788437605001', 1926, 15),
('América', '9788437605002', 1927, 15),

-- Albert Camus (ID 16)
('El extranjero', '9788437605003', 1942, 16),
('La peste', '9788437605004', 1947, 16),
('La caída', '9788437605005', 1956, 16),

-- Jean-Paul Sartre (ID 17)
('La náusea', '9788437605006', 1938, 17),
('El ser y la nada', '9788437605007', 1943, 17),

-- Haruki Murakami (ID 18)
('Tokio Blues', '9788437605008', 1987, 18),
('Kafka en la orilla', '9788437605009', 2002, 18),
('1Q84', '9788437605010', 2009, 18),
('Norwegian Wood', '9788437605011', 1987, 18),

-- J.K. Rowling (ID 19)
('Harry Potter y la piedra filosofal', '9788437605012', 1997, 19),
('Harry Potter y la cámara secreta', '9788437605013', 1998, 19),
('Harry Potter y el prisionero de Azkaban', '9788437605014', 1999, 19),
('Harry Potter y el cáliz de fuego', '9788437605015', 2000, 19),
('Harry Potter y la Orden del Fénix', '9788437605016', 2003, 19),
('Harry Potter y el misterio del príncipe', '9788437605017', 2005, 19),
('Harry Potter y las reliquias de la muerte', '9788437605018', 2007, 19),

-- Stephen King (ID 20)
('El resplandor', '9788437605019', 1977, 20),
('It', '9788437605020', 1986, 20),
('Carrie', '9788437605021', 1974, 20),
('Misery', '9788437605022', 1987, 20),
('El cementerio', '9788437605023', 1983, 20),

-- Agatha Christie (ID 21)
('Asesinato en el Orient Express', '9788437605024', 1934, 21),
('Muerte en el Nilo', '9788437605025', 1937, 21),
('Diez negritos', '9788437605026', 1939, 21),
('El asesinato de Roger Ackroyd', '9788437605027', 1926, 21),

-- Arthur Conan Doyle (ID 22)
('Estudio en escarlata', '9788437605028', 1887, 22),
('El signo de los cuatro', '9788437605029', 1890, 22),
('Las aventuras de Sherlock Holmes', '9788437605030', 1892, 22),
('El sabueso de los Baskerville', '9788437605031', 1902, 22),

-- Edgar Allan Poe (ID 23)
('El cuervo y otros poemas', '9788437605032', 1845, 23),
('Los crímenes de la calle Morgue', '9788437605033', 1841, 23),
('El gato negro', '9788437605034', 1843, 23),

-- Mark Twain (ID 24)
('Las aventuras de Tom Sawyer', '9788437605035', 1876, 24),
('Las aventuras de Huckleberry Finn', '9788437605036', 1884, 24),
('Un yanqui en la corte del Rey Arturo', '9788437605037', 1889, 24),

-- Charles Dickens (ID 25)
('Oliver Twist', '9788437605038', 1838, 25),
('David Copperfield', '9788437605039', 1850, 25),
('Grandes esperanzas', '9788437605040', 1861, 25),
('Historia de dos ciudades', '9788437605041', 1859, 25),
('Cuento de Navidad', '9788437605042', 1843, 25);

INSERT INTO autores (nombre)
SELECT nombre FROM autores_ejemplo e
WHERE NOT EXISTS (SELECT FROM autores a WHERE a.nombre = e.nombre)
ORDER BY n;

INSERT INTO obras (titulo, autor_id)
SELECT DISTINCT e.titulo, a.id
FROM libros_ejemplo e JOIN autores_ejemplo USING (n) JOIN autores a USING (nombre);

INSERT INTO libros (obra_id, isbn, ano_publicacion)
SELECT o.id, e.isbn, e.ano
FROM libros_ejemplo e
JOIN autores_ejemplo USING (n)
JOIN autores a USING (nombre)
JOIN obras o ON o.autor_id = a.id AND o.titulo = e.titulo
ORDER BY e.isbn;

INSERT INTO ejemplares (libro_id, codigo)
SELECT l.id, 'BIB-' || lpad(l.id::text, 6, '0') || '-' || copia
FROM libros l JOIN libros_ejemplo e USING (isbn), generate_series(1, 2) copia
ORDER BY l.id, copia;

COMMIT;
