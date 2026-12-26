# Decisiones de diseño

El modelo de datos y la concurrencia están en [modelo.md](modelo.md).

## Sesiones con token opaco, no JWT

`POST /token` devuelve un token aleatorio y la base guarda solo su SHA-256. Se revoca al cerrar sesión o cambiar la clave, y no obliga a custodiar una clave de firma. Cuesta una consulta por petición con sesión, que va por la clave primaria. Se usa como un token de OAuth2 cualquiera, también desde `/docs`.

Las claves se guardan con scrypt, que viene en la biblioteca estándar, con uno de los perfiles que [recomienda OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Un email desconocido tarda lo mismo en fallar que una clave incorrecta.

## Una transacción por petición

Se confirma antes de responder: si la base no pudo guardar, el cliente no recibe un «creado». Cualquier error la deshace entera.

## Errores

Todos salen como [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html). El código que un programa debe mirar es `type`; `detail` es para personas y puede cambiar. Una carrera que llega hasta la base se traduce por el nombre de la restricción que saltó, no por el texto del mensaje.

## Búsqueda

PostgreSQL guarda junto a cada título y cada nombre de autor una copia sin tildes ni mayúsculas (columnas generadas `titulo_buscable` y `nombre_buscable`), con un índice de trigramas. Ocupa más, pero buscar no vuelve a quitar tildes fila a fila. `%` y `_` se buscan como texto. Con una o dos letras no hay trigramas y PostgreSQL recorre la tabla.

La función que las calcula, `normalizar`, está declarada `IMMUTABLE`, como exige una columna generada. Si algún día se cambia el diccionario de `unaccent`, hay que recalcularlas: `UPDATE obras SET titulo = titulo` y `UPDATE autores SET nombre = nombre`.

## Paginación

`skip` y `limit`, en un orden fijo. Primero se eligen los `id` de la página y después se cargan sus datos, así que lo que se salta casi no cuesta.

## Rendimiento

@@TABLA@@

## Lo que se dejó fuera

- **Varios autores por obra:** la API identifica al autor con un solo `autor_id`.
- **El dígito de control del ISBN no se comprueba:** los datos de ejemplo llevan números inventados.
- **Tarifas y plazos por tipo de socio o de libro:** hay una sola regla para todos, en `.env`.
- **Caché, réplicas y sesiones asíncronas:** con estas cifras no hacen falta.
