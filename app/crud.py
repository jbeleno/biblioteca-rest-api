"""Data access layer for the Biblioteca API.

SQLAlchemy 2.0 style: uses ``select()`` + ``Session.execute()`` instead of
``Session.query()`` (which is deprecated as of 2.0).
"""
from __future__ import annotations

from typing import Optional, Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app import models, schemas


def _normalize_isbn(raw: str) -> str:
    """Strip dashes and spaces from an ISBN string."""
    return raw.replace("-", "").replace(" ", "")


def _build_search_query(
    titulo: Optional[str] = None,
    autor: Optional[str] = None,
) -> Select:
    """Build the SELECT for search by title or author name (case-insensitive)."""
    stmt: Select = select(models.Libro)
    conditions = []

    if titulo:
        conditions.append(models.Libro.titulo.ilike(f"%{titulo}%"))

    if autor:
        stmt = stmt.join(models.Autor)
        conditions.append(models.Autor.nombre.ilike(f"%{autor}%"))

    if conditions:
        stmt = stmt.where(or_(*conditions))

    return stmt


def get_autor(db: Session, autor_id: int) -> Optional[models.Autor]:
    return db.execute(
        select(models.Autor).where(models.Autor.id == autor_id)
    ).scalar_one_or_none()


def get_autor_by_nombre(db: Session, nombre: str) -> Optional[models.Autor]:
    return db.execute(
        select(models.Autor).where(models.Autor.nombre == nombre)
    ).scalar_one_or_none()


def create_autor(db: Session, autor: schemas.AutorCreate) -> models.Autor:
    db_autor = models.Autor(nombre=autor.nombre)
    db.add(db_autor)
    db.commit()
    db.refresh(db_autor)
    return db_autor


def get_libro(db: Session, libro_id: int) -> Optional[models.Libro]:
    return db.execute(
        select(models.Libro)
        .options(joinedload(models.Libro.autor))
        .where(models.Libro.id == libro_id)
    ).scalar_one_or_none()


def get_libro_by_isbn(db: Session, isbn: str) -> Optional[models.Libro]:
    return db.execute(
        select(models.Libro).where(models.Libro.isbn == isbn)
    ).scalar_one_or_none()


def get_libros(
    db: Session,
    skip: int = 0,
    limit: int = 10,
    autor_id: Optional[int] = None,
    ano: Optional[int] = None,
) -> Sequence[models.Libro]:
    stmt = select(models.Libro).options(joinedload(models.Libro.autor))

    if autor_id is not None:
        stmt = stmt.where(models.Libro.autor_id == autor_id)
    if ano is not None:
        stmt = stmt.where(models.Libro.ano_publicacion == ano)

    stmt = stmt.offset(skip).limit(limit)
    return db.execute(stmt).scalars().all()


def count_libros(
    db: Session,
    autor_id: Optional[int] = None,
    ano: Optional[int] = None,
) -> int:
    stmt = select(func.count()).select_from(models.Libro)

    if autor_id is not None:
        stmt = stmt.where(models.Libro.autor_id == autor_id)
    if ano is not None:
        stmt = stmt.where(models.Libro.ano_publicacion == ano)

    return db.execute(stmt).scalar_one()


def search_libros(
    db: Session,
    titulo: Optional[str] = None,
    autor: Optional[str] = None,
    skip: int = 0,
    limit: int = 10,
) -> Sequence[models.Libro]:
    stmt = (
        _build_search_query(titulo, autor)
        .options(joinedload(models.Libro.autor))
        .offset(skip)
        .limit(limit)
    )
    return db.execute(stmt).scalars().all()


def count_search_libros(
    db: Session,
    titulo: Optional[str] = None,
    autor: Optional[str] = None,
) -> int:
    stmt = _build_search_query(titulo, autor).with_only_columns(func.count()).order_by(None)
    return db.execute(stmt).scalar_one()


def create_libro(db: Session, libro: schemas.LibroCreate) -> models.Libro:
    autor = get_autor(db, libro.autor_id)
    if not autor:
        raise ValueError(f"Autor con ID {libro.autor_id} no existe")

    isbn_clean = _normalize_isbn(libro.isbn)
    if get_libro_by_isbn(db, isbn_clean):
        raise ValueError(f"Libro con ISBN {isbn_clean} ya existe")

    db_libro = models.Libro(
        titulo=libro.titulo,
        isbn=isbn_clean,
        ano_publicacion=libro.ano_publicacion,
        autor_id=libro.autor_id,
    )
    db.add(db_libro)
    db.commit()
    db.refresh(db_libro)

    # Re-fetch with relationship eager-loaded so the response includes the author.
    return db.execute(
        select(models.Libro)
        .options(joinedload(models.Libro.autor))
        .where(models.Libro.id == db_libro.id)
    ).scalar_one()


def update_libro(
    db: Session,
    libro_id: int,
    libro_update: schemas.LibroUpdate,
) -> Optional[models.Libro]:
    db_libro = get_libro(db, libro_id)
    if not db_libro:
        return None

    update_data = libro_update.model_dump(exclude_unset=True, exclude_none=True)

    if "autor_id" in update_data:
        if not get_autor(db, update_data["autor_id"]):
            raise ValueError(f"Autor con ID {update_data['autor_id']} no existe")

    if "isbn" in update_data:
        isbn_clean = _normalize_isbn(update_data["isbn"])
        existing = get_libro_by_isbn(db, isbn_clean)
        if existing and existing.id != libro_id:
            raise ValueError(f"Libro con ISBN {isbn_clean} ya existe")
        update_data["isbn"] = isbn_clean

    for field, value in update_data.items():
        setattr(db_libro, field, value)

    db.commit()
    db.refresh(db_libro)

    return db.execute(
        select(models.Libro)
        .options(joinedload(models.Libro.autor))
        .where(models.Libro.id == libro_id)
    ).scalar_one()


def delete_libro(db: Session, libro_id: int) -> bool:
    db_libro = get_libro(db, libro_id)
    if not db_libro:
        return False
    db.delete(db_libro)
    db.commit()
    return True
