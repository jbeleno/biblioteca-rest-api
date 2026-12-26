"""Shared by every module: identifiers, text, search and pages."""
from collections.abc import Sequence
from typing import Annotated

from fastapi import Depends, Path, Query
from pydantic import AfterValidator, BaseModel, StringConstraints
from sqlalchemy import ColumnElement, Select, SQLColumnExpression, func, inspect, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.base import ExecutableOption

from app.database import Base

MAX_INTEGER = 2_147_483_647


def _without_nul[T: (str, str | None)](text: T) -> T:
    if text and "\x00" in text:
        raise ValueError("No puede contener el carácter nulo")
    return text


Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1), AfterValidator(_without_nul)
]
SearchText = Annotated[str | None, Query(max_length=300), AfterValidator(_without_nul)]
PathId = Annotated[int, Path(ge=1, le=MAX_INTEGER)]
OptionalId = Annotated[int | None, Query(ge=1, le=MAX_INTEGER)]


def contains(column: SQLColumnExpression[str], text: str) -> ColumnElement[bool]:
    """Whatever the accents and capitals of ``text``; the column must have none."""
    # Escaped once normalized, which turns signs such as ％ into wildcards
    escaped = func.regexp_replace(func.normalizar(text.strip()), r"([\\%_])", r"\\\1", "g")
    return column.contains(escaped)


class Paging:
    def __init__(
        self,
        skip: Annotated[int, Query(ge=0, le=MAX_INTEGER, description="Cuántos saltar")] = 0,
        limit: Annotated[int, Query(ge=1, le=100, description="Cuántos devolver")] = 10,
    ) -> None:
        self.skip = skip
        self.limit = limit


Page = Annotated[Paging, Depends()]


class Listing[Item](BaseModel):
    items: list[Item]
    total: int
    skip: int
    limit: int


def paginate[Row: Base](
    db: Session, rows: Select[Row], page: Paging, details: Sequence[ExecutableOption] = ()
) -> dict[str, object]:
    """One page of ``rows``, which must come ordered: otherwise pages repeat and skip rows.

    The ids are chosen first, so that ``details`` are loaded for the page and not for the skipped.
    """
    entity: type[Row] = rows.column_descriptions[0]["entity"]
    key = inspect(entity).primary_key[0]
    count = rows.with_only_columns(func.count(), maintain_column_froms=True).order_by(None)
    chosen = rows.with_only_columns(key, maintain_column_froms=True)
    ids = db.scalars(chosen.offset(page.skip).limit(page.limit)).all()
    found = db.scalars(select(entity).where(key.in_(ids)).options(*details)) if ids else ()
    by_id = {getattr(row, key.name): row for row in found}
    return {
        "items": [by_id[id_] for id_ in ids if id_ in by_id],
        "total": db.scalar(count),
        "skip": page.skip,
        "limit": page.limit,
    }
