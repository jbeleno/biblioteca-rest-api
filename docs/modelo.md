# Modelo de datos y concurrencia

## Tablas

```mermaid
erDiagram
    autores ||--o{ obras : escribe
    obras ||--|{ libros : "se publica en"
    libros ||--o{ ejemplares : "está en"
    ejemplares ||--o{ prestamos : "se presta en"
    socios ||--o{ prestamos : pide
    prestamos ||--o| multas : genera
    obras ||--o{ reservas : "se espera en"
    socios ||--o{ reservas : hace
    ejemplares |o--o{ reservas : "se aparta para"
    socios ||--o{ sesiones : abre

    autores { int id PK
              varchar nombre }
    obras { int id PK
            varchar titulo "único por autor"
            int autor_id FK }
    libros { int id PK
             int obra_id FK
             varchar isbn UK
             int ano_publicacion }
    ejemplares { int id PK
                 int libro_id FK
                 varchar codigo UK
                 timestamptz baja_en }
    socios { int id PK
             varchar email UK "en minúsculas"
             varchar rol "socio o bibliotecario"
             varchar clave_hash "scrypt" }
    sesiones { bytea token_hash PK "SHA-256"
               int socio_id FK
               timestamptz vence_en }
    prestamos { int id PK
                int ejemplar_id FK
                int socio_id FK
                timestamptz prestado_en
                date vence_el
                timestamptz devuelto_en
                int renovaciones }
    multas { int id PK
             int prestamo_id FK, UK
             numeric monto "12,2"
             timestamptz pagada_en }
    reservas { int id PK
               int obra_id FK
               int socio_id FK
               varchar estado
               int ejemplar_id FK
               timestamptz lista_hasta }
```

Un **libro** de la API es una edición: tiene ISBN y año. El título y el autor son de la **obra**, que comparten sus ediciones, y lo que se presta es un **ejemplar**. Se reserva la obra, no la edición: sirve el primer ejemplar que vuelva.

Cambiar el título o el autor de un libro renombra la obra si es su única edición; si hay más, solo se mueve esa.

## Lo que garantiza la base

| Regla | Cómo |
|---|---|
| Un ejemplar no tiene dos préstamos abiertos | índice único parcial `uq_prestamos_abierto` |
| Un ejemplar no se aparta para dos personas | índice único parcial `uq_reservas_ejemplar` |
| Una reserva viva por socio y obra | índice único parcial `uq_reservas_viva` |
| Solo una reserva `lista` tiene ejemplar y plazo | `CHECK ck_reservas_apartado` |
| Una multa por préstamo, mayor que cero y exacta | `UNIQUE`, `CHECK` y `NUMERIC(12,2)` |
| Nada con historial se borra | claves foráneas `ON DELETE RESTRICT`; los ejemplares se dan de baja |

Los instantes son `timestamptz`. El vencimiento es una fecha: los días de retraso se cuentan en la zona de la biblioteca (`ZONA_HORARIA`), no en la del servidor.

## La cola de reservas

```mermaid
stateDiagram-v2
    [*] --> en_cola
    en_cola --> lista : hay un ejemplar para su turno
    lista --> cumplida : se lo lleva
    lista --> caducada : pasa DIAS_RECOGIDA
    lista --> en_cola : dan de baja el ejemplar
    en_cola --> cancelada
    lista --> cancelada
```

Regla: mientras alguien espera, ningún ejemplar de la obra está libre. Cada operación que mueve ejemplares termina repartiéndolos por orden de llegada (`app/circulacion/queue.py`).

Una reserva sin recoger caduca en la siguiente operación sobre su obra que termine bien. Hasta entonces, si alguien espera, `disponibles` es 0. `python -m app.cli caducar` pasa el turno en las obras que nadie toca; se puede programar cada hora.

## Dos personas a la vez

Toda operación de circulación espera su turno con un candado de fila sobre la **obra**, y sobre el **socio** cuando hay cupos. El orden es siempre socio, obra (si son dos, primero la de `id` menor) y después libros y ejemplares: en otro orden se bloquean entre sí. Los índices únicos parciales son la última defensa, también para quien escriba en la base sin pasar por la API.

`app/tests/test_concurrencia.py` lanza ocho o más peticiones simultáneas contra PostgreSQL: el último ejemplar se presta una vez, el cupo se respeta y una devolución repetida genera una sola multa.

## Migrar desde la versión 2

`alembic upgrade head` agrupa los libros con el mismo autor y título exacto en una obra y conserva los `id`, los ISBN y las fechas. Los libros quedan sin ejemplares, porque la base anterior no dice cuántos hay: se añaden con `POST /libros/{id}/ejemplares`.

Con Docker hay que copiar los datos antes de actualizar: la versión 2 usa PostgreSQL 15 y esta, PostgreSQL 19 con un volumen nuevo, que empieza vacío.

```bash
docker compose up -d db                                     # todavía en la versión 2
docker compose exec -T db pg_dump -U postgres biblioteca_db > copia.sql
docker compose down
git pull
docker compose up -d --wait db
docker compose exec -T db psql -U postgres -d biblioteca_db -v ON_ERROR_STOP=1 < copia.sql
docker compose up --build
```

El volumen anterior (`biblioteca-rest-api_postgres_data`) no se borra. Si ya arrancaste la versión 3 sin copia, para los contenedores, borra solo el volumen `biblioteca-rest-api_postgres19_data` y empieza por el primer comando después de `git checkout 255b3f4`, que es la versión 2; en lugar de `git pull`, `git checkout main`.

`alembic downgrade 94c64939026d` devuelve el esquema y los libros de la versión 2, pero borra socios, ejemplares, préstamos, reservas y multas.
