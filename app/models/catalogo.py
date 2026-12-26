"""Catalogue: an author's work, its editions (``Libro``, one per ISBN) and their copies."""
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, MappedColumn, mapped_column, query_expression, relationship

from app.database import Base


def searchable(column: str) -> MappedColumn[str]:
    """What PostgreSQL keeps of another column to search in it: no accents, no capitals."""
    normalized = Computed(f"normalizar({column}::text)", persisted=True)
    return mapped_column(Text, normalized, deferred=True)


def search_index(name: str, column: str) -> Index:
    """Trigram index, which serves ``LIKE '%text%'``."""
    return Index(name, column, postgresql_using="gin", postgresql_ops={column: "gin_trgm_ops"})


class Autor(Base):
    __tablename__ = "autores"
    __table_args__ = (
        search_index("ix_autores_busqueda", "nombre_buscable"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200))
    nombre_buscable: Mapped[str] = searchable("nombre")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Obra(Base):
    __tablename__ = "obras"
    __table_args__ = (
        UniqueConstraint("autor_id", "titulo", name="uq_obras_autor_titulo"),
        search_index("ix_obras_busqueda", "titulo_buscable"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(300))
    titulo_buscable: Mapped[str] = searchable("titulo")
    autor_id: Mapped[int] = mapped_column(ForeignKey("autores.id", ondelete="RESTRICT"))

    autor: Mapped[Autor] = relationship()


class Libro(Base):
    __tablename__ = "libros"
    __table_args__ = (CheckConstraint("ano_publicacion > 1000", name="check_ano_valido"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    obra_id: Mapped[int] = mapped_column(ForeignKey("obras.id", ondelete="RESTRICT"), index=True)
    isbn: Mapped[str] = mapped_column(String(17), unique=True, index=True)
    ano_publicacion: Mapped[int] = mapped_column(index=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    obra: Mapped[Obra] = relationship()

    # Filled in by the queries that ask for them
    ejemplares: Mapped[int] = query_expression()
    disponibles: Mapped[int] = query_expression()

    @property
    def titulo(self) -> str:
        return self.obra.titulo

    @property
    def autor(self) -> Autor:
        return self.obra.autor

    @property
    def autor_id(self) -> int:
        return self.obra.autor_id


class Ejemplar(Base):
    __tablename__ = "ejemplares"

    id: Mapped[int] = mapped_column(primary_key=True)
    libro_id: Mapped[int] = mapped_column(ForeignKey("libros.id", ondelete="RESTRICT"), index=True)
    codigo: Mapped[str] = mapped_column(String(40), unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    baja_en: Mapped[datetime | None]

    libro: Mapped[Libro] = relationship()
