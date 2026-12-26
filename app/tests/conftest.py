"""Every test runs on PostgreSQL, with the schema that the migrations leave."""
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, connect
from app.main import app
from app.models import Autor, Base
from app.tests.library import Library
from app.tests.server import server_url, temporary_database


@pytest.fixture(scope="session")
def server() -> Iterator[str]:
    with server_url() as url:
        yield url


@pytest.fixture(scope="session")
def schema(server: str) -> Iterator[None]:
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
        session.flush()
        yield session


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    with TestClient(app) as api:
        yield api


@pytest.fixture
def library(db: Session, client: TestClient) -> Library:
    return Library(db, client)
