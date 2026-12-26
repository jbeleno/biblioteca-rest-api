# Biblioteca API — REST API para gestión de biblioteca

[![CI](https://github.com/jbeleno/biblioteca-rest-api/actions/workflows/ci.yml/badge.svg)](https://github.com/jbeleno/biblioteca-rest-api/actions/workflows/ci.yml)

API REST en **FastAPI + SQLAlchemy + PostgreSQL** para gestionar libros y sus autores: CRUD de libros, búsqueda parcial sin distinguir mayúsculas, filtros y paginación. Esquema versionado con Alembic y tests por capa.

## Instalación con Docker

Requisitos: Docker con Compose.

```bash
git clone https://github.com/jbeleno/biblioteca-rest-api.git
cd biblioteca-rest-api
cp .env.example .env          # cambia DB_PASSWORD si no es solo para probar
docker compose up --build
```

La API queda en http://localhost:8000 (documentación en `/docs`) y PostgreSQL en `localhost:5435`. Las migraciones se aplican al arrancar.

En otra terminal, carga los datos de ejemplo (25 autores y 96 libros) y comprueba:

```bash
docker compose exec -T db psql -U postgres -d biblioteca_db < app/data/seed.sql
curl http://localhost:8000/health
curl "http://localhost:8000/libros/buscar?autor=borges"
```

En PowerShell, el primer comando es `Get-Content app/data/seed.sql | docker compose exec -T db psql -U postgres -d biblioteca_db`.

## Instalación sin Docker

Requisitos: [uv](https://docs.astral.sh/uv/) (instala Python si no lo tienes; 3.12 o superior) y un PostgreSQL en marcha con su cliente `psql`.

```bash
git clone https://github.com/jbeleno/biblioteca-rest-api.git
cd biblioteca-rest-api
uv sync
cp .env.example .env          # ajusta DATABASE_URL a tu servidor
createdb -h localhost -p 5435 -U postgres biblioteca_db
uv run alembic upgrade head
psql postgresql://postgres:postgres@localhost:5435/biblioteca_db -f app/data/seed.sql
uv run uvicorn app.main:app --reload
```

`.env.example` apunta al puerto 5435; un PostgreSQL local suele escuchar en el 5432. También sirve usar solo la base del compose: `docker compose up -d db` (y omite `createdb`).

## Problemas típicos

- **`DB_PASSWORD is required`**: falta `.env`.
- **`connection refused`**: PostgreSQL no está en marcha o el puerto de `DATABASE_URL` no es el suyo.
- **`Autor con ID 1 no existe`**: la base está vacía; carga `app/data/seed.sql`.
- **Puerto ocupado**: cambia `API_PORT` o `DB_PORT_HOST` en `.env`.
- **Venías de la versión con PostgreSQL 15**: el compose usa ahora PostgreSQL 19 en un volumen nuevo. Los datos anteriores siguen en el volumen `postgres_data` y no se migran solos.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado de la API |
| POST | `/libros` | Crear libro (`201`) |
| GET | `/libros` | Listar, con `autor_id`, `ano`, `skip` y `limit` (máximo 100) |
| GET | `/libros/buscar` | Buscar por `titulo` o `autor` (al menos uno; con los dos, coincide cualquiera) |
| GET | `/libros/{id}` | Obtener |
| PUT | `/libros/{id}` | Actualizar los campos enviados |
| DELETE | `/libros/{id}` | Eliminar (`204`) |

No hay endpoints de autores: se crean por SQL.

```bash
curl -X POST http://localhost:8000/libros \
  -H "Content-Type: application/json" \
  -d '{"titulo": "Rayuela", "isbn": "978-99-999-9999-9", "ano_publicacion": 1963, "autor_id": 5}'
```

Las listas responden `{"items": [...], "total": 96, "skip": 0, "limit": 10}`.

Errores: `422` datos inválidos, `400` autor inexistente o búsqueda sin criterios, `404` libro inexistente, `409` ISBN repetido.

Reglas: ISBN de 10 o 13 dígitos (se quitan guiones y espacios) y único; año mayor que 1000 y no futuro; título de 1 a 300 caracteres. Borrar un autor en la base borra sus libros.

## Tests

```bash
uv run pytest                 # usa SQLite en un archivo test.db, no necesita PostgreSQL
uv run pytest --cov=app
uv run ruff check .
```

La CI además aplica las migraciones y el seed sobre PostgreSQL y construye la imagen.

## Estructura

```
app/
  main.py          rutas
  crud.py          acceso a datos
  models.py        modelos ORM
  schemas.py       validación
  database.py      conexión y sesión
  data/seed.sql    datos de ejemplo
  tests/           CRUD, schemas y endpoints
alembic/           migraciones
docs/decisiones.md autenticación, escalado, paginación y seguridad
```

## Licencia

Proyecto académico/portafolio. Disponible para fines educativos.
