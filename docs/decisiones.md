# Preguntas técnicas y decisiones de diseño

Cómo escalaría, aseguraría y extendería el proyecto. Lo que se describe en condicional no está implementado.

## Autenticación y autorización

No hay. Lo haría con **JWT y OAuth2**:

- Endpoint `/token` que recibe credenciales y devuelve un JWT de expiración corta (15-30 min), con **refresh tokens** de expiración más larga.
- Contraseñas hasheadas con Argon2 o bcrypt.
- Roles (`admin`, `editor`, `reader`) como claims del JWT.
- Endpoints protegidos con una dependencia de FastAPI.

## Escalado

Ya está: índices en las columnas de filtro y un pool de conexiones con `pool_pre_ping`.

- Corto plazo: **Redis** para cachear listados y búsquedas frecuentes, y rate limiting.
- Si crece: balanceador frente a varias réplicas de la API, réplicas de lectura de PostgreSQL y sesiones async.

## Paginación

Está implementada como **limit-offset**: `skip` (0 por defecto) y `limit` (10 por defecto, máximo 100), con `items`, `total`, `skip` y `limit` en la respuesta. Para volúmenes grandes usaría paginación por cursor, que no recorre las filas anteriores; a esta escala limit-offset basta.

## Seguridad

Ya está:

- Consultas construidas con SQLAlchemy, sin SQL concatenado.
- Validación de entrada con Pydantic.
- Credenciales por variables de entorno.
- Restricciones `UNIQUE`, `NOT NULL` y `ON DELETE CASCADE` en la base de datos.

Falta para producción: CORS restringido (hoy `*`), HTTPS, rate limiting, cabeceras de seguridad y escaneo de dependencias.

## Pendiente

- Endpoints para autores (hoy solo se crean por SQL).
- Autenticación y rate limiting.
- Sesiones async de SQLAlchemy.
- Paginación por cursor.
