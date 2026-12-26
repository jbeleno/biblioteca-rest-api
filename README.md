# Biblioteca API — REST API para gestión de biblioteca

API REST en **FastAPI + SQLAlchemy + PostgreSQL** para llevar una biblioteca: catálogo con búsqueda sin tildes, ejemplares, préstamos con renovación, reservas en cola, multas y cuentas de socio y bibliotecario.

## Instalación con Docker

Requisitos: Docker con Compose.

```bash
git clone https://github.com/jbeleno/biblioteca-rest-api.git
cd biblioteca-rest-api
cp .env.example .env          # cambia DB_PASSWORD si no es solo para probar
docker compose up --build
```

La API queda en http://localhost:8000 (documentación en `/docs`) y PostgreSQL en `localhost:5435`. Las migraciones se aplican al arrancar.

En otra terminal, carga los datos de ejemplo (25 autores, 96 libros y dos ejemplares de cada uno) y crea la primera cuenta de bibliotecario, que pide la clave:

```bash
docker compose exec -T db psql -U postgres -d biblioteca_db < app/data/seed.sql
docker compose exec api python -m app.cli bibliotecario "Bea Ruiz" bea@example.com
curl "http://localhost:8000/libros/buscar?autor=garcia"
```

En PowerShell, el primer comando es `Get-Content app/data/seed.sql | docker compose exec -T db psql -U postgres -d biblioteca_db`.

## Instalación sin Docker

Requisitos: [uv](https://docs.astral.sh/uv/) (instala Python si no lo tienes; 3.12 o superior) y PostgreSQL 14 o superior con sus extensiones `unaccent` y `pg_trgm`, que vienen en el paquete `contrib`.

```bash
git clone https://github.com/jbeleno/biblioteca-rest-api.git
cd biblioteca-rest-api
uv sync
cp .env.example .env          # ajusta DATABASE_URL a tu servidor
createdb -h localhost -p 5435 -U postgres biblioteca_db
uv run alembic upgrade head
psql postgresql://postgres:postgres@localhost:5435/biblioteca_db -f app/data/seed.sql
uv run python -m app.cli bibliotecario "Bea Ruiz" bea@example.com
uv run uvicorn app.main:app --reload
```

`.env.example` apunta al puerto 5435; un PostgreSQL local suele escuchar en el 5432. También sirve usar solo la base del compose: `docker compose up -d db` (y omite `createdb`).

## Un préstamo de principio a fin

```bash
API=http://localhost:8000
TOKEN=$(curl -s $API/token -d "username=bea@example.com" --data-urlencode "password=TU_CLAVE" \
  | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])")

curl -X POST $API/socios -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"nombre": "Ana Gil", "email": "ana@example.com", "clave": "una frase larga"}'
curl -X POST $API/prestamos -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"ejemplar_id": 1, "socio_id": 2}'
curl -X POST $API/prestamos/1/devolucion -H "Authorization: Bearer $TOKEN"
```

En `/docs`, el botón **Authorize** hace lo mismo con el email y la clave.

## Endpoints

| Método | Ruta | Quién | Descripción |
|---|---|---|---|
| GET | `/health` | todos | Responde si la API y la base funcionan |
| GET | `/libros` | todos | Listar, con `autor_id`, `ano` y `obra_id` |
| GET | `/libros/buscar` | todos | Por `titulo` o `autor`, sin distinguir tildes ni mayúsculas |
| GET | `/libros/{id}` | todos | Obtener, con sus ejemplares disponibles |
| POST · PUT · DELETE | `/libros`, `/libros/{id}` | bibliotecario | Crear, cambiar los campos enviados y eliminar |
| GET · POST | `/autores` | todos · bibliotecario | Listar (con `nombre`) y crear |
| GET · POST | `/libros/{id}/ejemplares` | todos · bibliotecario | Ver y añadir ejemplares |
| DELETE | `/ejemplares/{id}` | bibliotecario | Dar de baja, sin perder su historial |
| POST · DELETE | `/token` | todos · socio | Iniciar y cerrar sesión |
| GET · POST | `/socios` | bibliotecario | Listar (con `buscar`) y crear |
| GET | `/socios/yo` | socio | La cuenta propia |
| PUT | `/socios/yo/clave` | socio | Cambiar la clave; cierra todas las sesiones |
| GET · POST | `/prestamos` | socio · bibliotecario | Listar (`abiertos`, `vencidos`) y prestar |
| POST | `/prestamos/{id}/renovacion` | socio | Alargar el plazo desde hoy |
| POST | `/prestamos/{id}/devolucion` | bibliotecario | Devolver; si llega tarde, crea la multa |
| GET · POST | `/reservas` | socio | Listar y ponerse en la cola de una obra |
| DELETE | `/reservas/{id}` | socio | Cancelar |
| GET | `/multas` | socio | Listar (`pendientes`) |
| POST | `/multas/{id}/pago` | bibliotecario | Marcar como pagada |

Un socio solo ve y toca lo suyo; un bibliotecario, lo de todos.

Las listas aceptan `skip` y `limit` (máximo 100) y responden `{"items": [...], "total": 96, "skip": 0, "limit": 10}`.

Los errores siguen el [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html), y `type` identifica el caso:

```json
{"type": "urn:biblioteca:ejemplar_prestado", "title": "Conflict", "status": 409,
 "detail": "El ejemplar 1 ya está prestado"}
```

`400` autor inexistente o búsqueda sin criterios · `401` sin sesión · `403` sin permiso · `404` no existe · `409` lo impide una regla de la biblioteca · `422` datos inválidos, con la lista `errores` por campo · `503` la base no responde.

## Reglas

- **Catálogo:** ISBN único de 10 o 13 caracteres (se quitan guiones y espacios); año mayor que 1000 y no futuro; título de 1 a 300 caracteres. Un libro con ejemplares no se borra.
- **Préstamo:** 14 días, cinco por socio y dos renovaciones. Con un préstamo vencido o una multa sin pagar no se presta, renueva ni reserva. No se renueva lo que otra persona espera.
- **Reserva:** por orden de llegada. El ejemplar que vuelve se guarda tres días para quien sigue.
- **Multa:** 500,00 por día de retraso, hasta 20.000,00. Los montos viajan como texto (`"1500.00"`) para que nadie los redondee.

Los números se cambian en `.env` (ver `.env.example`).

## Comprobar antes de publicar

```bash
./comprobar.sh
```

Pasa estilo, tipos y tests con cobertura en Python 3.12 y 3.14 sobre PostgreSQL 19, levanta la imagen y recorre este README. Necesita uv y Docker; usa contenedores propios y los borra al acabar.

Para una vuelta rápida mientras programas:

```bash
uv run pytest
uv run ruff check .
uv run mypy
```

Los tests corren sobre PostgreSQL: levantan uno temporal si `initdb` está en el `PATH`, o usan el servidor de `TEST_DATABASE_URL`, donde crean y borran sus propias bases.

## Problemas típicos

- **`DB_PASSWORD is required`**: falta `.env`.
- **`connection refused`** o `503`: PostgreSQL no está en marcha o el puerto de `DATABASE_URL` no es el suyo.
- **`Autor con ID 1 no existe`**: la base está vacía; carga `app/data/seed.sql`.
- **`401` al crear un libro**: hace falta la sesión de un bibliotecario.
- **`extension "unaccent" is not available`**: instala el paquete `contrib` de tu PostgreSQL.
- **Puerto ocupado**: cambia `API_PORT` o `DB_PORT_HOST` en `.env`.
- **Vienes de la versión 2**: `alembic upgrade head` conserva tus libros; con Docker, copia antes los datos. [Cómo se hace](docs/modelo.md#migrar-desde-la-versión-2).

## Estructura

```
app/
  main.py          aplicación y /health
  config.py        ajustes y reglas de la biblioteca
  database.py      conexión y transacción por petición
  errors.py        errores y su respuesta
  common.py        tipos y paginación
  models/          tablas
  catalogo/        autores, obras y libros
  socios/          cuentas, sesiones y permisos
  circulacion/     ejemplares, préstamos, reservas y multas
  cli.py           primera cuenta y reservas caducadas
  data/seed.sql    datos de ejemplo
  tests/
alembic/           migraciones
docs/modelo.md     tablas, garantías de la base y concurrencia
docs/decisiones.md por qué está hecho así y cuánto rinde
```

Cada módulo separa `router.py` (HTTP), `schemas.py` (qué entra y qué sale) y el resto (reglas). `circulacion` usa `catalogo`, nunca al revés.

## Licencia

Proyecto académico/portafolio. Disponible para fines educativos.
