"""Pytest configuration for the Biblioteca API.

Forces a SQLite test database **before** ``app.main`` is imported, so the
production engine is never instantiated against PostgreSQL during tests.
"""
import os

# IMPORTANT: must run before any ``app.*`` import so ``app.database`` picks
# up the SQLite URL when its module-level engine is created.
os.environ["DATABASE_URL"] = "sqlite:///./test.db"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

TEST_DATABASE_URL = "sqlite:///./test.db"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
    expire_on_commit=False,
)


@pytest.fixture(scope="function")
def db():
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_autor_data():
    return {"nombre": "Gabriel García Márquez"}


@pytest.fixture
def sample_libro_data():
    return {
        "titulo": "Cien años de soledad",
        "isbn": "9788437604947",
        "ano_publicacion": 1967,
        "autor_id": 1,
    }
