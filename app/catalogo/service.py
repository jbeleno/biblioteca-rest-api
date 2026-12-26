"""Catalogue use cases."""
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload, with_expression

from app.catalogo.schemas import AutorCreate, LibroCreate, LibroUpdate
from app.catalogo.search import matching
from app.catalogo.works import (
    change_work,
    find_work,
    forget_empty_work,
    lock_works,
    moved_meanwhile,
    work_id,
)
from app.common import contains
from app.errors import DomainError, InvalidRequest, NotFound, conflicts
from app.models import Autor, Ejemplar, Libro, Obra
from app.models.availability import AWAITED, FREE

_copies = select(func.count()).where(Ejemplar.libro_id == Libro.id).correlate(Libro)
LIBRO_DETAILS = (
    joinedload(Libro.obra).joinedload(Obra.autor),
    with_expression(Libro.ejemplares, _copies.where(Ejemplar.baja_en.is_(None)).scalar_subquery()),
    with_expression(Libro.disponibles, _copies.where(FREE, ~AWAITED).scalar_subquery()),
)


def filter_libros(
    autor_id: int | None = None, ano: int | None = None, obra_id: int | None = None
) -> Select[Libro]:
    found = select(Libro).order_by(Libro.id)
    if autor_id is not None:
        found = found.where(Libro.obra_id.in_(select(Obra.id).where(Obra.autor_id == autor_id)))
    if ano is not None:
        found = found.where(Libro.ano_publicacion == ano)
    if obra_id is not None:
        found = found.where(Libro.obra_id == obra_id)
    return found


def search_libros(titulo: str | None, autor: str | None) -> Select[Libro]:
    titulo, autor = (titulo or "").strip(), (autor or "").strip()
    if not titulo and not autor:
        raise InvalidRequest("busqueda_vacia", "Se requiere al menos titulo o autor")
    return select(Libro).where(matching(titulo, autor)).order_by(Libro.id)


def search_autores(nombre: str | None) -> Select[Autor]:
    found = select(Autor).order_by(Autor.id)
    return found.where(contains(Autor.nombre_buscable, nombre)) if nombre else found


def get_libro(db: Session, libro_id: int) -> Libro:
    libro = db.get(Libro, libro_id, options=LIBRO_DETAILS, populate_existing=True)
    if libro is None:
        raise NotFound("libro_no_encontrado", f"Libro con ID {libro_id} no encontrado")
    return libro


def create_autor(db: Session, data: AutorCreate) -> Autor:
    autor = Autor(nombre=data.nombre)
    db.add(autor)
    db.flush()
    return autor


def create_libro(db: Session, data: LibroCreate) -> Libro:
    libro = Libro(
        obra_id=work_id(db, data.autor_id, data.titulo),
        isbn=data.isbn,
        ano_publicacion=data.ano_publicacion,
    )
    with conflicts(db, ix_libros_isbn=_repeated_isbn(data.isbn)):
        db.add(libro)
    return get_libro(db, libro.id)


def update_libro(db: Session, libro_id: int, data: LibroUpdate) -> Libro:
    libro = get_libro(db, libro_id)
    autor_id, titulo = data.autor_id or libro.autor_id, data.titulo or libro.titulo
    libro = lock_libro(db, libro_id, find_work(db, autor_id, titulo))
    if (autor_id, titulo) != (data.autor_id or libro.autor_id, data.titulo or libro.titulo):
        raise moved_meanwhile()
    with conflicts(db, ix_libros_isbn=_repeated_isbn(data.isbn or libro.isbn)):
        libro.isbn = data.isbn or libro.isbn
        libro.ano_publicacion = data.ano_publicacion or libro.ano_publicacion
    if (autor_id, titulo) != (libro.autor_id, libro.titulo):
        change_work(db, libro, autor_id, titulo)
    return get_libro(db, libro_id)


def delete_libro(db: Session, libro_id: int) -> None:
    libro = lock_libro(db, libro_id)
    in_use = DomainError(
        "libro_con_ejemplares", f"Libro con ID {libro_id} tiene ejemplares y no se puede eliminar"
    )
    with conflicts(db, ejemplares_libro_id_fkey=in_use):
        db.delete(libro)
    forget_empty_work(db, libro.obra_id)


def lock_libro(db: Session, libro_id: int, destination: int | None = None) -> Libro:
    """The book as it is once its work is ours, and the one it moves to if there is one."""
    obra_id = get_libro(db, libro_id).obra_id
    lock_works(db, obra_id, destination)
    libro = get_libro(db, libro_id)
    if libro.obra_id != obra_id:
        raise moved_meanwhile()
    return libro


def _repeated_isbn(isbn: str) -> DomainError:
    return DomainError("isbn_repetido", f"Libro con ISBN {isbn} ya existe")
