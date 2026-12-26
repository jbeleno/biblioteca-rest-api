"""The migrations on a database that was already in use."""
from collections.abc import Iterator
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from app.config import settings
from app.tests.server import temporary_database

INITIAL = "94c64939026d"
ALEMBIC = Config("alembic.ini")
BOOKS = [
    (1, "Rayuela", "9780000000001", 1963, 1, "2024-02-29 23:59:59.5"),
    (2, "Rayuela", "9780000000002", 1984, 1, "2024-03-01 00:00:00"),
    (3, "rayuela", "9780000000003", 1990, 1, "2024-03-01 00:00:00"),
    (7, "Rayuela", "9780000000004", 2001, 2, "2024-03-01 00:00:00"),
    (9, "   ", "978000000000²", 2999, 2, "2024-03-01 00:00:00"),
]


@pytest.fixture
def used(server: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """A database of the first version, with data, and a function to query it."""
    with temporary_database(server, "biblioteca_vieja") as url:
        monkeypatch.setattr(settings, "database_url", url)
        command.upgrade(ALEMBIC, INITIAL)
        engine = create_engine(url, isolation_level="AUTOCOMMIT")
        with engine.connect() as connection:
            connection.execute(text(
                "INSERT INTO autores VALUES (1, 'Cortázar', '2024-01-01'), (2, 'Eco', '2024-01-01')"
            ))
            for libro in BOOKS:
                connection.exec_driver_sql(
                    "INSERT INTO libros VALUES (%s, %s, %s, %s, %s, %s)", libro
                )
            yield lambda query: [tuple(map(str, row)) for row in connection.execute(text(query))]
        engine.dispose()


BEFORE = (
    "SELECT id, titulo, isbn, ano_publicacion, autor_id, created_at::text FROM libros ORDER BY id"
)
AFTER = (
    "SELECT l.id, titulo, isbn, ano_publicacion, autor_id, (created_at AT TIME ZONE 'UTC')::text"
    " FROM libros l JOIN obras o ON o.id = obra_id ORDER BY l.id"
)


def test_books_survive_the_upgrade_and_the_way_back(used: Any) -> None:
    original = used(BEFORE)

    command.upgrade(ALEMBIC, "head")
    assert used(AFTER) == original
    assert used("SELECT count(*) FROM obras") == [("4",)]
    assert used("SELECT obra_id FROM libros WHERE id IN (1, 2) GROUP BY 1") == [("1",)]

    command.downgrade(ALEMBIC, INITIAL)
    assert used(BEFORE) == original


def test_the_models_describe_what_the_migrations_build(schema: None) -> None:
    command.check(ALEMBIC)

