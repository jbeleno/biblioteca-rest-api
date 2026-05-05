# Biblioteca API — REST API para gestión de biblioteca

[![Python](https://img.shields.io/badge/Python-3.11+-3670A0?style=flat-square&logo=python&logoColor=ffdd54)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-336791?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?style=flat-square)](https://www.sqlalchemy.org/)
[![Pytest](https://img.shields.io/badge/Pytest-7.4-0A9EDC?style=flat-square&logo=pytest&logoColor=white)](https://pytest.org/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)](https://www.docker.com/)

API REST en **FastAPI + PostgreSQL** para gestionar libros y autores: CRUD completo, búsqueda parcial case-insensitive, filtros y paginación. Suite de tests por capa (CRUD, schemas, endpoints), validaciones de dominio (ISBN, año), y entorno reproducible con Docker Compose.

> Hecho como prueba técnica/portafolio: enfocado en mostrar **decisiones técnicas explícitas** — separación por capas, tests con fixtures, validaciones con Pydantic, healthcheck, paginación con metadata — y respondidas en la sección de **Preguntas Técnicas** al final.

---

## Highlights

- 🧱 **Separación por capas**: `main.py` (routes) → `crud.py` (data access) → `models.py` + `schemas.py` (ORM + validación). Sin lógica mezclada en endpoints.
- ⚡ **Stack actualizado**: SQLAlchemy 2.0 typed style (`Mapped[T]`, `mapped_column`), FastAPI `lifespan` (no `@on_event` deprecado), Pydantic V2 con `ConfigDict`, `datetime.now(UTC)` (no `utcnow` deprecado).
- 🗄️ **Migraciones con Alembic** — el container ejecuta `alembic upgrade head` automáticamente en startup. Schema versionado, no `create_all()` ciego.
- 🔍 **Búsqueda + filtros + paginación** con metadata (`total`, `skip`, `limit`) en todas las respuestas de listas.
- ✅ **Validaciones de dominio** con Pydantic V2: ISBN-10/13 con limpieza de guiones, año entre 1000 y el año actual, longitudes.
- 🧪 **58 tests pasando** organizados por capa (CRUD, schemas, endpoints) con fixtures SQLite en memoria.
- 🐳 **Entorno reproducible** con Docker Compose (Postgres con healthcheck + API con hot reload + Alembic auto-aplicado).
- 📚 **Swagger/OpenAPI** auto-generado en `/docs` y `/redoc`.
- 📦 **Seed data** (`app/data/seed.sql`) con 25 autores y 100+ libros para probar al instante.

## Stack

| Categoría | Tecnología |
|---|---|
| Framework | FastAPI 0.104 |
| ORM | SQLAlchemy 2.0 (`pool_pre_ping=True`) |
| Validación | Pydantic 2.5 + pydantic-settings |
| Base de datos | PostgreSQL 15 (Alpine) |
| Driver | psycopg2-binary |
| Servidor | uvicorn (`[standard]`) |
| Tests | pytest, pytest-asyncio, pytest-cov, httpx |
| Contenerización | Docker + Docker Compose |
| Config | python-dotenv |

---

## Quick start

### Opción 1 — Docker (recomendado)

```bash
git clone https://github.com/jbeleno/biblioteca-rest-api.git
cd biblioteca-rest-api

cp .env.example .env
# Editar .env (DB_PASSWORD es obligatorio)

docker-compose up --build
```

Esto levanta:
- **PostgreSQL** en `localhost:5435` (5432 dentro de la red Docker)
- **API FastAPI** en `localhost:8000` con hot reload

### Verificar

```bash
curl http://localhost:8000/health
# {"status": "healthy", "message": "API is running"}
```

### Cargar datos de ejemplo (opcional)

```bash
# Linux / macOS / Git Bash
docker-compose exec -T db psql -U postgres -d biblioteca_db < app/data/seed.sql

# Windows PowerShell
Get-Content app/data/seed.sql | docker-compose exec -T db psql -U postgres -d biblioteca_db
```

Inserta 25 autores y 100+ libros.

### Opción 2 — Local sin Docker

```bash
python -m venv venv
source venv/bin/activate          # macOS/Linux
# venv\Scripts\activate            # Windows

pip install -r requirements.txt

# Configurar .env con DATABASE_URL apuntando a tu Postgres local
cp .env.example .env

# Aplicar migraciones de Alembic
alembic upgrade head

uvicorn app.main:app --reload
```

---

## Endpoints

API documentada en `/docs` (Swagger UI) y `/redoc`.

### Health

| Método | Path | Descripción |
|---|---|---|
| GET | `/health` | Health check |

### Libros

| Método | Path | Descripción |
|---|---|---|
| POST | `/libros` | Crear libro |
| GET | `/libros` | Listar (filtros + paginación) |
| GET | `/libros/{id}` | Obtener por ID |
| PUT | `/libros/{id}` | Actualizar |
| DELETE | `/libros/{id}` | Eliminar (`204 No Content`) |
| GET | `/libros/buscar` | Buscar por título o autor (parcial, case-insensitive) |

### Ejemplo: crear un libro

```bash
curl -X POST http://localhost:8000/libros \
  -H "Content-Type: application/json" \
  -d '{
    "titulo": "Cien años de soledad",
    "isbn": "9788437604947",
    "ano_publicacion": 1967,
    "autor_id": 1
  }'
```

**Códigos de respuesta**:
- `201 Created` — éxito
- `400 Bad Request` — datos inválidos o autor inexistente
- `409 Conflict` — ISBN duplicado

### Ejemplo: listar con filtros

```bash
GET /libros?ano=2000&skip=0&limit=10
```

**Respuesta**:

```json
{
  "items": [...],
  "total": 50,
  "skip": 0,
  "limit": 10
}
```

> `limit` máximo: 100 (para evitar consultas pesadas accidentales).

### Ejemplo: búsqueda

```bash
GET /libros/buscar?titulo=soledad&autor=García
```

Al menos uno de `titulo` o `autor` es requerido.

---

## Modelo de datos

### `autores`

| Columna | Tipo | Notas |
|---|---|---|
| `id` | Integer | PK |
| `nombre` | String(200) | not null |

### `libros`

| Columna | Tipo | Notas |
|---|---|---|
| `id` | Integer | PK |
| `titulo` | String(300) | not null |
| `isbn` | String(17) | unique, not null |
| `ano_publicacion` | Integer | constraint: > 1000 y ≤ año actual |
| `autor_id` | Integer | FK → `autores.id`, **ON DELETE CASCADE** |

### Relaciones

- **One-to-many**: un autor tiene muchos libros.
- **Many-to-one**: un libro pertenece a un autor.
- Eliminar un autor borra sus libros (CASCADE).

## Validaciones (Pydantic)

| Campo | Regla |
|---|---|
| `isbn` | 10 o 13 dígitos exactos · guiones limpiados automáticamente · único en BD |
| `ano_publicacion` | `> 1000` y `≤ año_actual` |
| `titulo` | 1-300 caracteres |
| `nombre` (autor) | 1-200 caracteres |

---

## Tests

```bash
# Todas las pruebas
pytest

# Con verbosidad
pytest -v

# Con cobertura
pytest --cov=app --cov-report=html
# Reporte en htmlcov/index.html

# Un archivo específico
pytest app/tests/test_endpoints.py
```

**Estructura de tests:**

```
app/tests/
├── conftest.py          # Fixtures: client, sample data, db setup
├── test_crud.py         # Capa de acceso a datos
├── test_schemas.py      # Validación Pydantic (ISBN, año, longitudes)
└── test_endpoints.py    # Endpoints HTTP (status codes, body, headers)
```

> Separar por capa permite identificar el origen del fallo en segundos: `test_schemas` falla → problema de validación; `test_crud` falla → problema de query/ORM; `test_endpoints` falla → problema de routing/serialización.

---

## Estructura del proyecto

```
biblioteca-rest-api/
├── app/
│   ├── __init__.py
│   ├── main.py            # FastAPI app, routes, healthcheck
│   ├── database.py        # Engine, sessionmaker, get_db, typed Base
│   ├── alembic/           # Migraciones (configuradas por env.py)
│   ├── alembic.ini
│   ├── models.py          # SQLAlchemy ORM (Autor, Libro)
│   ├── schemas.py         # Pydantic schemas + validators
│   ├── crud.py            # Operaciones de datos
│   ├── data/
│   │   └── seed.sql       # 25 autores + 100+ libros
│   └── tests/
│       ├── conftest.py
│       ├── test_crud.py
│       ├── test_schemas.py
│       └── test_endpoints.py
├── Dockerfile             # Python 3.11-slim + libpq + gcc
├── docker-compose.yml     # Postgres + API con healthcheck
├── .env.example
├── requirements.txt
└── README.md
```

---

## Preguntas técnicas (decisiones de diseño)

> Esta sección es una autoexplicación de cómo escalaría/aseguraría/extendería el proyecto. Útil como contexto para revisión técnica.

### ¿Cómo manejarías autenticación y autorización?

**JWT con OAuth2** (estándar en FastAPI):

- Endpoint `/token` que recibe credenciales y devuelve un JWT con expiración corta (15-30 min).
- Contraseñas hasheadas con **bcrypt** (nunca en plano).
- Roles (`admin`, `editor`, `reader`) embebidos en el JWT como claims.
- Endpoints protegidos con `Depends(verify_token)` de FastAPI.
- **Refresh tokens** con expiración más larga para no obligar re-login frecuente.

### ¿Cómo escalarías la aplicación?

**Corto plazo:**
- **Redis** para cachear consultas frecuentes (listados, búsquedas comunes).
- **Connection pooling** ya está activo (`pool_pre_ping=True`).
- **Índices** en columnas de filtro/búsqueda (`autor_id`, `ano_publicacion`, `isbn`).

**Si crece:**
- **Nginx** como load balancer frente a múltiples réplicas de la API.
- **Read replicas** de PostgreSQL para separar lecturas/escrituras.
- **Horizontal scaling** con Docker Swarm / Kubernetes.

**Adicionales:**
- **Rate limiting** (slowapi o nivel proxy).
- **Async/await** para operaciones I/O intensivas (FastAPI ya soporta nativo).

### ¿Cómo implementarías paginación?

Está implementada con el patrón **limit-offset**:

- Query params `skip` (default 0) y `limit` (default 10, max 100).
- Aplicado con `.offset(skip).limit(limit)` en SQLAlchemy.
- Respuesta incluye metadata: `items`, `total`, `skip`, `limit`.
- `limit` capeado a 100 para evitar abuso.

Para datasets muy grandes consideraría **cursor-based pagination** (más eficiente que offset, evita re-escanear las filas anteriores), pero para esta escala limit-offset es suficiente y más simple.

### ¿Cómo asegurarías la aplicación?

**Capa de aplicación:**
- **SQL injection**: cubierta — sólo SQLAlchemy ORM, sin queries concatenadas.
- **Validación de input**: Pydantic en todos los endpoints.
- **CORS** restrictivo en producción (no `*`).
- **HTTPS obligatorio** en producción.

**Operacional:**
- **Rate limiting** para frenar fuerza bruta.
- **Headers de seguridad**: `X-Frame-Options`, `Content-Security-Policy`, `Strict-Transport-Security`.
- **Secrets en env vars**, nunca commiteados (este repo ya lo cumple).
- **Dependency scanning** con `pip-audit` o Dependabot.

**A nivel de BD:**
- **Constraints UNIQUE** y NOT NULL donde aplica.
- **CASCADE** explícito en FKs cuando es comportamiento deseado.

La idea es **defensa en profundidad**: varias capas, no depender de una sola.

---

## Mejoras pendientes (deuda técnica reconocida)

- **Async DB** con `asyncpg` y SQLAlchemy 2.0 async sessions (cambia toda la capa de DB y los tests; alto valor bajo carga real).
- **Auth real** con JWT (ver sección anterior).
- **Rate limiting** (`slowapi`) en endpoints públicos.
- **CI con GitHub Actions** que corra `pytest` en cada PR.
- **Cursor-based pagination** opcional para datasets grandes.
- **Endpoint de autores** explícito (hoy se gestionan implícitamente vía relación).

---

## Licencia

Proyecto académico/portafolio. Disponible para fines educativos.
