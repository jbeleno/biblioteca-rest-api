"""Books and authors through the API."""
import pytest
from fastapi.testclient import TestClient

from app.tests.library import ANA, Library, code

NEW = {"titulo": "Cien años", "isbn": "978-84-376-0494-7", "ano_publicacion": 1967, "autor_id": 1}


def titles(library: Library, path: str) -> list[str]:
    return [libro["titulo"] for libro in library.call("GET", path)["items"]]


def test_create_read_and_delete(library: Library) -> None:
    libro = library.call("POST", "/libros", NEW, status=201)

    assert libro == library.call("GET", f"/libros/{libro['id']}")
    assert libro["isbn"] == "9788437604947"
    assert libro["autor"]["nombre"] == "Gabriel García Márquez"
    assert (libro["ejemplares"], libro["disponibles"]) == (0, 0)
    assert libro["created_at"].endswith("Z")

    library.call("DELETE", f"/libros/{libro['id']}", status=204)
    assert library.sql("SELECT count(*) FROM obras").scalar() == 0
    for method in ("GET", "DELETE"):
        problem = library.call(method, f"/libros/{libro['id']}", status=404)
        assert code(problem) == "libro_no_encontrado"


def test_the_isbn_is_unique(library: Library) -> None:
    library.call("POST", "/libros", NEW, status=201)
    other = library.book()

    assert code(library.call("POST", "/libros", NEW, status=409)) == "isbn_repetido"
    problem = library.call("PUT", f"/libros/{other['id']}", {"isbn": NEW["isbn"]}, status=409)
    assert problem["detail"] == "Libro con ISBN 9788437604947 ya existe"


def test_the_author_must_exist(library: Library) -> None:
    libro = library.book()

    library.call("POST", "/libros", NEW | {"autor_id": 99}, status=400)
    problem = library.call("PUT", f"/libros/{libro['id']}", {"autor_id": 99}, status=400)
    assert problem["detail"] == "Autor con ID 99 no existe"


def test_update_changes_only_what_is_sent(library: Library) -> None:
    libro = library.book()

    changed = library.call(
        "PUT", f"/libros/{libro['id']}", {"titulo": None, "ano_publicacion": 1970}
    )

    assert changed == libro | {"ano_publicacion": 1970}
    library.call("PUT", "/libros/999", {"titulo": "x"}, status=404)


def test_editions_of_a_work_share_it_until_one_is_retitled(library: Library) -> None:
    first, second = library.book("Rayuela"), library.book("Rayuela")
    assert first["obra_id"] == second["obra_id"]

    moved = library.call("PUT", f"/libros/{second['id']}", {"titulo": "Rayuela anotada"})

    assert moved["titulo"] == "Rayuela anotada"
    assert library.call("GET", f"/libros/{first['id']}")["titulo"] == "Rayuela"
    assert titles(library, f"/libros?obra_id={first['obra_id']}") == ["Rayuela"]

    back = library.call("PUT", f"/libros/{second['id']}", {"titulo": "Rayuela"})
    assert back["obra_id"] == first["obra_id"]
    assert library.sql("SELECT count(*) FROM obras").scalar() == 1


def test_editions_do_not_enter_or_leave_a_work_with_people_waiting(library: Library) -> None:
    libro, _ = library.book("Rayuela"), library.book("Rayuela")
    other = library.book("Otra")
    library.reserve(libro["obra_id"], ANA)

    for libro_id, titulo in ((libro["id"], "Nueva"), (other["id"], "Rayuela")):
        problem = library.call("PUT", f"/libros/{libro_id}", {"titulo": titulo}, status=409)
        assert code(problem) == "obra_con_reservas"


def test_a_book_with_copies_is_not_deleted(library: Library) -> None:
    libro = library.book(copies=1)

    problem = library.call("DELETE", f"/libros/{libro['id']}", status=409)

    assert code(problem) == "libro_con_ejemplares"


def test_filters_and_pages(library: Library) -> None:
    other = library.call("POST", "/autores", {"nombre": "Julio Cortázar"}, status=201)
    for year in range(2000, 2015):
        library.book(f"Libro {year}", copies=0, ano_publicacion=year)
    library.book("Rayuela", copies=0, autor_id=other["id"])

    assert titles(library, "/libros?ano=2003") == ["Libro 2003"]
    assert titles(library, f"/libros?autor_id={other['id']}") == ["Rayuela"]
    page = library.call("GET", "/libros?skip=10&limit=10")
    assert (len(page["items"]), page["total"], page["skip"], page["limit"]) == (6, 16, 10, 10)


def test_pages_do_not_repeat_books_while_somebody_edits(library: Library) -> None:
    for n in range(12):
        library.book(f"Libro {n}", copies=0)
    library.sql("ANALYZE")  # with statistics, the planner reads the table as it is on disk
    seen = []
    for skip in range(0, 12, 3):
        items = library.call("GET", f"/libros?skip={skip}&limit=3")["items"]
        seen += [libro["id"] for libro in items]
        library.call("PUT", f"/libros/{items[0]['id']}", {"ano_publicacion": 1999})

    assert seen == sorted(set(seen))
    assert len(seen) == 12


@pytest.mark.parametrize(
    ("query", "found"),
    [
        ("titulo=canción", ["CANCIÓN de otoño"]),
        ("titulo=cancion", ["CANCIÓN de otoño"]),
        ("autor=garcia marquez", ["CANCIÓN de otoño", "100% lana"]),
        ("titulo=%25", ["100% lana"]),
        ("titulo=_", []),
        ("titulo=\\", []),
        ("titulo=％", ["100% lana"]),
        ("titulo=＿", []),
        ("titulo=Otoño&autor=nadie", ["CANCIÓN de otoño"]),
        ("titulo=zzz", []),
    ],
)
def test_search_ignores_accents_and_takes_wildcards_literally(
    library: Library, query: str, found: list[str]
) -> None:
    library.book("CANCIÓN de otoño", copies=0)
    library.book("100% lana", copies=0)

    assert titles(library, f"/libros/buscar?{query}") == found


def test_search_needs_a_criterion(library: Library) -> None:
    for query in ("", "?titulo=%20"):
        problem = library.call("GET", f"/libros/buscar{query}", status=400)
        assert problem["detail"] == "Se requiere al menos titulo o autor"


def test_authors_are_listed_and_searched(library: Library) -> None:
    library.call("POST", "/autores", {"nombre": "Julio Cortázar"}, status=201)

    assert library.call("GET", "/autores")["total"] == 2
    found = library.call("GET", "/autores?nombre= cortazar ")["items"]
    assert [autor["nombre"] for autor in found] == ["Julio Cortázar"]


@pytest.mark.parametrize(
    "path",
    ["/libros/99999999999", "/libros?skip=99999999999999999999", "/libros?autor_id=99999999999",
     "/libros/buscar?titulo=%00", "/autores?nombre=%00", "/libros?limit=101", "/libros/abc"],
)
def test_impossible_values_are_the_clients_fault(client: TestClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["errores"]


def test_a_row_loaded_by_hand_does_not_break_the_listing(library: Library) -> None:
    library.book("Preventa", copies=0)
    library.sql("UPDATE libros SET ano_publicacion = 2999, isbn = 'raro'")

    assert library.call("GET", "/libros")["items"][0]["ano_publicacion"] == 2999
