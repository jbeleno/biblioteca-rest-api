"""Every test runs on PostgreSQL, with the schema that the migrations leave."""
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, settings
from app.database import SessionLocal, connect
from app.main import app
from app.models import Autor, Base, Rol, Socio
from app.socios.security import hash_password
from app.tests.library import PASSWORD, Library
from app.tests.server import server_url, temporary_database

HASH = hash_password(PASSWORD)


@pytest.fixture(scope="session")
def server() -> Iterator[str]:
    with server_url() as url:
        yield url


@pytest.fixture(scope="session")
def schema(server: str) -> Iterator[None]:
    for name, field in Settings.model_fields.items():
        setattr(settings, name, field.default)  # whatever the .env of this machine says
    with temporary_database(server, "biblioteca_test") as url:
        settings.database_url = url
        command.upgrade(Config("alembic.ini"), "head")
        engine = connect(url)
        SessionLocal.configure(bind=engine)
        yield
        engine.dispose()


@pytest.fixture
def db(schema: None) -> Iterator[Session]:
    """A session that sees what the API has committed, on empty tables."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with SessionLocal() as session:
        session.connection(execution_options={"isolation_level": "AUTOCOMMIT"})
        session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))
        session.add(Autor(nombre="Gabriel García Márquez"))
        session.add(Socio(nombre="Bea", email="bea@example.com", rol=Rol.BIBLIOTECARIO,
                          clave_hash=HASH))
        session.add_all(
            Socio(nombre=f"Socio {n}", email=f"socio{n}@example.com", clave_hash=HASH)
            for n in range(2, 12)
        )
        session.flush()
        yield session


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    """Nobody's client: it carries no session."""
    with TestClient(app) as anonymous:
        yield anonymous


@pytest.fixture
def library(db: Session, client: TestClient) -> Library:
    return Library(db, client)
