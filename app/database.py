"""Engine, declarative base and the session each request works with."""
from collections.abc import AsyncIterator, Iterator
from datetime import datetime
from typing import Annotated, ClassVar

from anyio import Semaphore
from fastapi import Depends
from sqlalchemy import DateTime, Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

CONNECTIONS = 40


def connect(url: str) -> Engine:
    """Every session runs with these settings, whatever the server says.

    - UTC, so that the dates in the responses do not depend on it.
    - Plans made for each text searched: a plan for any text reads the whole index for short ones.
    """
    options = "-c timezone=UTC -c plan_cache_mode=force_custom_plan"
    return create_engine(
        url,
        connect_args={"options": options},
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=CONNECTIONS - 10,
    )


engine = connect(settings.database_url)
SessionLocal = sessionmaker(engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {datetime: DateTime(timezone=True)}


_turns = Semaphore(CONNECTIONS)


async def wait_for_turn() -> AsyncIterator[None]:
    """As many requests at once as connections; the rest wait here, without holding a thread.

    A request keeps its connection while it changes threads: with more requests than connections,
    some would hold every thread waiting for a connection and the others, the other way round.
    """
    async with _turns:
        yield


def get_db(_: Annotated[None, Depends(wait_for_turn, scope="function")]) -> Iterator[Session]:
    """One transaction per request: it commits if the route returns and rolls back if it raises."""
    with SessionLocal.begin() as db:
        yield db


# "function" commits before the response goes out, so nobody is told about unsaved work
Db = Annotated[Session, Depends(get_db, scope="function")]
