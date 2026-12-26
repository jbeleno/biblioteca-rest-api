"""SQLAlchemy 2.0 ORM models for the Biblioteca API."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utc_now() -> datetime:
    """Current UTC time, naive to match the ``timestamp without time zone`` columns."""
    # An aware value would be converted to the server's time zone on insert
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Autor(Base):
    __tablename__ = "autores"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now, nullable=False)

    libros: Mapped[List["Libro"]] = relationship(
        back_populates="autor",
        cascade="all, delete-orphan",
    )


class Libro(Base):
    __tablename__ = "libros"
    __table_args__ = (
        CheckConstraint("ano_publicacion > 1000", name="check_ano_valido"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    titulo: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    isbn: Mapped[str] = mapped_column(String(17), nullable=False, unique=True, index=True)
    ano_publicacion: Mapped[int] = mapped_column(nullable=False, index=True)
    autor_id: Mapped[int] = mapped_column(
        ForeignKey("autores.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(default=_utc_now, nullable=False)

    autor: Mapped["Autor"] = relationship(back_populates="libros")
