"""SQLAlchemy 2.0 setup for the Biblioteca API.

Reads DATABASE_URL from the environment (with safe fallback). Exposes:
- ``engine`` and ``SessionLocal`` for app code.
- ``Base`` (typed declarative base) for ORM models.
- ``get_db`` FastAPI dependency.
- ``init_db`` for non-Alembic local bootstrap (development only).
"""
from __future__ import annotations

import os
from typing import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

load_dotenv()

DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5435/biblioteca_db",
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 typed declarative base."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables.

    For development bootstrap only — production should use Alembic migrations.
    """
    Base.metadata.create_all(bind=engine)
