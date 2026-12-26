"""What the catalogue accepts and returns."""
import re
from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.common import MAX_INTEGER, Text


def _clean_isbn(isbn: str) -> str:
    cleaned = isbn.replace("-", "").replace(" ", "").upper()
    if not cleaned:
        raise ValueError("ISBN no puede estar vacío")
    if not re.fullmatch(r"[0-9]*X?", cleaned):
        raise ValueError("ISBN debe contener solo dígitos")
    if not re.fullmatch(r"[0-9]{13}|[0-9]{9}[0-9X]", cleaned):
        raise ValueError("ISBN debe tener 10 o 13 dígitos")
    return cleaned


def _check_year(year: int) -> int:
    current_year = datetime.now().year
    if year <= 1000:
        raise ValueError("Año de publicación debe ser mayor a 1000")
    if year > current_year:
        raise ValueError(f"Año de publicación no puede ser mayor al año actual ({current_year})")
    return year


Isbn = Annotated[
    str,
    AfterValidator(_clean_isbn),
    Field(description="10 o 13 dígitos; se quitan guiones y espacios", examples=["9788437604947"]),
]
Year = Annotated[
    int,
    AfterValidator(_check_year),
    Field(description="Mayor que 1000 y no futuro", examples=[1967]),
]
Title = Annotated[Text, StringConstraints(max_length=300), Field(examples=["Cien años de soledad"])]
AuthorId = Annotated[int, Field(ge=1, le=MAX_INTEGER, examples=[1])]


class AutorCreate(BaseModel):
    nombre: Annotated[
        Text, StringConstraints(max_length=200), Field(examples=["Gabriel García Márquez"])
    ]


class LibroCreate(BaseModel):
    titulo: Title
    isbn: Isbn
    ano_publicacion: Year
    autor_id: AuthorId


class LibroUpdate(BaseModel):
    """Only the fields sent, and not null, change."""

    titulo: Title | None = None
    isbn: Isbn | None = None
    ano_publicacion: Year | None = None
    autor_id: AuthorId | None = None

    @model_validator(mode="after")
    def validate_at_least_one_field(self) -> "LibroUpdate":
        if not self.model_dump(exclude_none=True):
            raise ValueError("Al menos un campo debe ser proporcionado para actualizar")
        return self


class AutorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    nombre: str = Field(examples=["Gabriel García Márquez"])
    created_at: datetime


class LibroResponse(BaseModel):
    """An edition. Editions of the same work share ``obra_id``."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    titulo: str = Field(examples=["Cien años de soledad"])
    isbn: str = Field(examples=["9788437604947"])
    ano_publicacion: int = Field(examples=[1967])
    autor_id: int = Field(examples=[1])
    autor: AutorResponse
    created_at: datetime
    obra_id: int = Field(examples=[1])
    ejemplares: int = Field(description="Los que tiene la biblioteca", examples=[3])
    disponibles: int = Field(description="Los que se pueden llevar ahora", examples=[1])
