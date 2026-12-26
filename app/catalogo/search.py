"""Search of books by title and author."""
from sqlalchemy import ColumnElement, Select, select, union

from app.common import contains
from app.models import Autor, Libro, Obra


def matching(titulo: str | None, autor: str | None) -> ColumnElement[bool]:
    """Books whose title or author contain the text; with both, either is enough."""
    works: list[Select[int]] = []
    if titulo:
        works.append(select(Obra.id).where(contains(Obra.titulo_buscable, titulo)))
    if autor:
        works.append(select(Obra.id).join(Obra.autor).where(contains(Autor.nombre_buscable, autor)))
    return Libro.obra_id.in_(union(*works) if len(works) > 1 else works[0])
