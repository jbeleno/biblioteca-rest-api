# Decisiones de diseño

El modelo de datos y la concurrencia están en [modelo.md](modelo.md).

## Sesiones con token opaco, no JWT

`POST /token` devuelve un token aleatorio y la base guarda solo su SHA-256. Se revoca al cerrar sesión o cambiar la clave, y no obliga a custodiar una clave de firma. Cuesta una consulta por petición con sesión, que va por la clave primaria. Se usa como un token de OAuth2 cualquiera, también desde `/docs`.

Las claves se guardan con scrypt, que viene en la biblioteca estándar, con uno de los perfiles que [recomienda OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Un email desconocido tarda lo mismo en fallar que una clave incorrecta.

## Una transacción por petición

Se confirma antes de responder: si la base no pudo guardar, el cliente no recibe un «creado». Cualquier error la deshace entera.

Entran a la vez tantas peticiones como conexiones hay (40 por proceso); las demás esperan su turno sin ocupar un hilo. Sin ese límite, unas se quedan con las conexiones y otras con los hilos, y nadie avanza.

## Errores

Todos salen como [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html). El código que un programa debe mirar es `type`; `detail` es para personas y puede cambiar. Una carrera que llega hasta la base se traduce por el nombre de la restricción que saltó, no por el texto del mensaje.

## Búsqueda

PostgreSQL guarda junto a cada título y cada nombre de autor una copia sin tildes ni mayúsculas (columnas generadas `titulo_buscable` y `nombre_buscable`), con un índice de trigramas. Ocupa más, pero buscar no vuelve a quitar tildes fila a fila. `%` y `_` se buscan como texto. Con una o dos letras no hay trigramas y PostgreSQL recorre la tabla.

La función que las calcula, `normalizar`, está declarada `IMMUTABLE`, como exige una columna generada. Si algún día se cambia el diccionario de `unaccent`, hay que recalcularlas: `UPDATE obras SET titulo = titulo` y `UPDATE autores SET nombre = nombre`.

## Paginación

`skip` y `limit`, en un orden fijo. Primero se eligen los `id` de la página y después se cargan sus datos, así que lo que se salta casi no cuesta.

## Rendimiento

Milisegundos por petición con 200 000 libros, 300 000 ejemplares, 520 000 préstamos y 20 000 socios generados, en un portátil Apple Silicon con PostgreSQL 14 y un solo proceso de uvicorn. Es la mediana de tres rondas en una máquina que hacía otras cosas a la vez.

| Petición | 1 cliente, p50 | 1 cliente, p95 | 8 clientes, p95 |
|---|---|---|---|
| Un libro | 1,2 | 1,6 | 5,8 |
| Lista, primera página | 6,6 | 7,1 | 15 |
| Lista, saltando 100 000 | 8,6 | 9,1 | 26 |
| Buscar un título raro | 4,1 | 4,4 | 11 |
| Buscar un título frecuente (9900 coincidencias) | 13 | 13 | 39 |
| Buscar dos letras (56 000 coincidencias) | 20 | 22 | 73 |
| Buscar por título o autor (20 000 coincidencias) | 47 | 60 | 83 |
| Préstamos vencidos | 2,4 | 2,9 | 26 |
| Todos los préstamos | 8,7 | 9,7 | 30 |

Una lista hace tres consultas (los `id`, sus datos y el total) y una más si lleva sesión, sea cual sea el tamaño de la página. Lo que más pesa en las búsquedas frecuentes es contar el total.

Las conexiones piden a PostgreSQL un plan para cada texto (`plan_cache_mode=force_custom_plan`). Con un plan común para todos, buscar dos letras recorre el índice entero.

## Lo que se dejó fuera

- **Varios autores por obra:** la API identifica al autor con un solo `autor_id`.
- **El dígito de control del ISBN no se comprueba:** los datos de ejemplo llevan números inventados.
- **Tarifas y plazos por tipo de socio o de libro:** hay una sola regla para todos, en `.env`.
- **Caché, réplicas y sesiones asíncronas:** con estas cifras no hacen falta.
