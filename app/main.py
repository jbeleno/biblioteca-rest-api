"""FastAPI entrypoint for the Biblioteca API.

Uses the modern ``lifespan`` async context manager (replaces the deprecated
``@app.on_event`` decorators removed in FastAPI ≥0.110).
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator, NoReturn, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db


def _to_http_error(e: ValueError) -> NoReturn:
    """Map domain ValueErrors to the right HTTP status code."""
    msg = str(e)
    if "ISBN" in msg and "ya existe" in msg:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)


def _serialize_libros(libros) -> list[dict]:
    return [schemas.LibroResponse.model_validate(libro).model_dump() for libro in libros]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Startup/shutdown hook.

    Schema management is delegated to **Alembic** (run ``alembic upgrade head``
    before starting the app — the docker-compose CMD does this automatically).
    Tests bypass this and create tables directly via the SQLite test fixture.
    """
    yield


app = FastAPI(
    title="Biblioteca API",
    description="API REST para gestionar una biblioteca con libros y autores.",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS — restrict origins explicitly in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "healthy", "message": "API is running"}


@app.post(
    "/libros",
    response_model=schemas.LibroResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Libros"],
)
def create_libro(
    libro: schemas.LibroCreate,
    db: Session = Depends(get_db),
) -> schemas.LibroResponse:
    try:
        db_libro = crud.create_libro(db=db, libro=libro)
    except ValueError as e:
        _to_http_error(e)
    return schemas.LibroResponse.model_validate(db_libro)


@app.get("/libros", response_model=dict, tags=["Libros"])
def list_libros(
    autor_id: Optional[int] = Query(None),
    ano: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    libros = crud.get_libros(db=db, skip=skip, limit=limit, autor_id=autor_id, ano=ano)
    total = crud.count_libros(db=db, autor_id=autor_id, ano=ano)

    return {
        "items": _serialize_libros(libros),
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@app.get("/libros/buscar", response_model=dict, tags=["Libros"])
def search_libros(
    titulo: Optional[str] = Query(None),
    autor: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict:
    titulo = titulo.strip() if titulo and titulo.strip() else None
    autor = autor.strip() if autor and autor.strip() else None

    if not titulo and not autor:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Se requiere al menos titulo o autor",
        )

    libros = crud.search_libros(db=db, titulo=titulo, autor=autor, skip=skip, limit=limit)
    total = crud.count_search_libros(db=db, titulo=titulo, autor=autor)

    return {
        "items": _serialize_libros(libros),
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@app.get("/libros/{libro_id}", response_model=schemas.LibroResponse, tags=["Libros"])
def get_libro(libro_id: int, db: Session = Depends(get_db)) -> schemas.LibroResponse:
    db_libro = crud.get_libro(db=db, libro_id=libro_id)
    if db_libro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Libro con ID {libro_id} no encontrado",
        )
    return schemas.LibroResponse.model_validate(db_libro)


@app.put("/libros/{libro_id}", response_model=schemas.LibroResponse, tags=["Libros"])
def update_libro(
    libro_id: int,
    libro_update: schemas.LibroUpdate,
    db: Session = Depends(get_db),
) -> schemas.LibroResponse:
    try:
        db_libro = crud.update_libro(db=db, libro_id=libro_id, libro_update=libro_update)
    except ValueError as e:
        _to_http_error(e)
    if db_libro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Libro con ID {libro_id} no encontrado",
        )
    return schemas.LibroResponse.model_validate(db_libro)


@app.delete(
    "/libros/{libro_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Libros"],
    response_class=Response,
)
def delete_libro(libro_id: int, db: Session = Depends(get_db)):
    if not crud.delete_libro(db=db, libro_id=libro_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Libro con ID {libro_id} no encontrado",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
