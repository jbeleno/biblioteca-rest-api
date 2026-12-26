"""Catalogue routes. Reading is public; changing it takes a librarian."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.catalogo import service
from app.catalogo.schemas import (
    AutorCreate,
    AutorResponse,
    LibroCreate,
    LibroResponse,
    LibroUpdate,
)
from app.catalogo.service import LIBRO_DETAILS
from app.common import Listing, OptionalId, Page, PathId, SearchText, paginate
from app.database import Db
from app.errors import problems
from app.socios.auth import librarian

router = APIRouter(responses=problems(422))
staff = [Depends(librarian)]


@router.get("/autores", response_model=Listing[AutorResponse], tags=["Autores"])
def list_autores(db: Db, page: Page, nombre: SearchText = None) -> dict[str, object]:
    return paginate(db, service.search_autores(nombre), page)


@router.post(
    "/autores", response_model=AutorResponse, status_code=status.HTTP_201_CREATED,
    dependencies=staff, responses=problems(400, 401, 403), tags=["Autores"],
)
def create_autor(db: Db, autor: AutorCreate) -> object:
    return service.create_autor(db, autor)


@router.get("/libros", response_model=Listing[LibroResponse], tags=["Libros"])
def list_libros(
    db: Db,
    page: Page,
    autor_id: OptionalId = None,
    ano: Annotated[int | None, Query(ge=0, le=9999, description="Año de publicación")] = None,
    obra_id: OptionalId = None,
) -> dict[str, object]:
    return paginate(db, service.filter_libros(autor_id, ano, obra_id), page, LIBRO_DETAILS)


@router.get(
    "/libros/buscar", response_model=Listing[LibroResponse], responses=problems(400),
    tags=["Libros"],
)
def search_libros(
    db: Db, page: Page, titulo: SearchText = None, autor: SearchText = None
) -> dict[str, object]:
    """Sin distinguir mayúsculas ni tildes. Con los dos, basta con que coincida uno."""
    return paginate(db, service.search_libros(titulo, autor), page, LIBRO_DETAILS)


@router.get(
    "/libros/{libro_id}", response_model=LibroResponse, responses=problems(404), tags=["Libros"]
)
def get_libro(db: Db, libro_id: PathId) -> object:
    return service.get_libro(db, libro_id)


@router.post(
    "/libros", response_model=LibroResponse, status_code=status.HTTP_201_CREATED,
    dependencies=staff, responses=problems(400, 401, 403, 409), tags=["Libros"],
)
def create_libro(db: Db, libro: LibroCreate) -> object:
    return service.create_libro(db, libro)


@router.put(
    "/libros/{libro_id}", response_model=LibroResponse,
    dependencies=staff, responses=problems(400, 401, 403, 404, 409), tags=["Libros"],
)
def update_libro(db: Db, libro_id: PathId, libro: LibroUpdate) -> object:
    return service.update_libro(db, libro_id, libro)


@router.delete(
    "/libros/{libro_id}", status_code=status.HTTP_204_NO_CONTENT,
    dependencies=staff, responses=problems(401, 403, 404, 409), tags=["Libros"],
)
def delete_libro(db: Db, libro_id: PathId) -> None:
    service.delete_libro(db, libro_id)
