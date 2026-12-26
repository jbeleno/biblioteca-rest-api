"""What each field admits."""
from datetime import datetime
from typing import Any

import pytest
from pydantic import ValidationError

from app.catalogo.schemas import AutorCreate, LibroCreate, LibroUpdate

BOOK: dict[str, Any] = {
    "titulo": "Rayuela", "isbn": "9788437604947", "ano_publicacion": 1963, "autor_id": 1
}
NEXT_YEAR = datetime.now().year + 1


@pytest.mark.parametrize(
    ("isbn", "stored"),
    [
        ("1234567890", "1234567890"),
        ("978-84-376-0494-7", "9788437604947"),
        ("978 84 376 0494 7", "9788437604947"),
        ("0-8044-2957-x", "080442957X"),
    ],
)
def test_isbn_is_stored_without_separators(isbn: str, stored: str) -> None:
    assert LibroCreate(**{**BOOK, "isbn": isbn}).isbn == stored


@pytest.mark.parametrize(
    "field",
    [
        *({"isbn": isbn} for isbn in ["", " - ", "123", "978843760494a", "978843760494²",
                                      "٩٧٨٨٤٣٧٦٠٤٩٤٧", "978843760494X"]),
        *({"ano_publicacion": year} for year in [500, 1000, NEXT_YEAR]),
        *({"titulo": title} for title in ["", "   ", "a" * 301, "a\x00b"]),
        {"autor_id": 0},
        {"autor_id": 2**31},
    ],
)
def test_wrong_values_are_rejected_when_creating_and_when_updating(field: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        LibroCreate(**{**BOOK, **field})
    with pytest.raises(ValidationError):
        LibroUpdate(**field)


@pytest.mark.parametrize("fields", [{}, {"titulo": None, "isbn": None}])
def test_an_update_needs_something_to_change(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError, match="Al menos un campo"):
        LibroUpdate(**fields)


@pytest.mark.parametrize("nombre", ["", "  ", "a" * 201])
def test_wrong_author_names_are_rejected(nombre: str) -> None:
    with pytest.raises(ValidationError):
        AutorCreate(nombre=nombre)
