"""Engine, declarative base and the session each request works with."""
from collections.abc import Iterator
from datetime import datetime
from typing import Annotated, ClassVar

from fastapi import Depends
from sqlalchemy import DateTime, Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def connect(url: str) -> Engine:
    """Sessions run in UTC, so the dates in the responses do not depend on the server."""
    in_utc = {"options": "-c timezone=UTC"}
    return create_engine(
        url, connect_args=in_utc, pool_pre_ping=True, pool_size=10, max_overflow=30
    )


engine = connect(settings.database_url)
SessionLocal = sessionmaker(engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {datetime: DateTime(timezone=True)}


def get_db() -> Iterator[Session]:
    """One transaction per request: it commits if the route returns and rolls back if it raises."""
    with SessionLocal.begin() as db:
        yield db


# "function" commits before the response goes out, so nobody is told about unsaved work
Db = Annotated[Session, Depends(get_db, scope="function")]
