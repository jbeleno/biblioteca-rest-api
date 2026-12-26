"""Several people at the same time, each on their own connection."""
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app.config import settings
from app.database import CONNECTIONS
from app.tests.library import ANA, BEA, Json, Library

MEMBERS = range(2, 10)


def at_once(library: Library, requests: list[tuple[int, str, str, Json | None]]) -> Counter[int]:
    """Fire every request together and count the answers by status."""
    start = Barrier(len(requests))
    sessions = {socio: library.headers(socio) for socio, *_ in requests}

    def fire(request: tuple[int, str, str, Json | None]) -> int:
        socio, method, path, body = request
        start.wait()
        return library.client.request(
            method, path, json=body, headers=sessions[socio]
        ).status_code

    with ThreadPoolExecutor(len(requests)) as pool:
        return Counter(pool.map(fire, requests))


@pytest.fixture(params=range(5))
def repeated(request: pytest.FixtureRequest) -> None:
    """A race is not lost every time: each test gets five chances."""


pytestmark = pytest.mark.usefixtures("repeated")


def lend(ejemplar_id: int) -> Callable[[int], tuple[int, str, str, Json]]:
    return lambda socio: (
        BEA, "POST", "/prestamos", {"ejemplar_id": ejemplar_id, "socio_id": socio}
    )


def test_the_last_copy_is_lent_once(library: Library) -> None:
    library.book()

    assert at_once(library, [lend(1)(socio) for socio in MEMBERS]) == {201: 1, 409: 7}
    assert library.sql("SELECT count(*) FROM prestamos").scalar() == 1


def test_the_last_copy_is_set_aside_once_and_the_rest_queue_up(library: Library) -> None:
    obra = library.book()["obra_id"]

    answers = at_once(
        library, [(socio, "POST", "/reservas", {"obra_id": obra}) for socio in MEMBERS]
    )

    assert answers == {201: 8}
    found = library.call("GET", "/reservas")["items"]
    assert Counter(r["estado"] for r in found) == {"lista": 1, "en_cola": 7}
    assert sorted(r["posicion"] for r in found if r["posicion"]) == list(range(1, 8))


def test_a_member_does_not_outrun_their_limit(library: Library) -> None:
    library.book(copies=8)

    answers = at_once(library, [lend(ejemplar)(ANA) for ejemplar in range(1, 9)])

    assert answers == {201: settings.max_prestamos, 409: 8 - settings.max_prestamos}


def test_a_loan_returned_twice_is_fined_once(library: Library) -> None:
    library.book()
    prestamo = library.lend(1, ANA)
    library.make_late(prestamo["id"], 3)

    answers = at_once(
        library, [(BEA, "POST", f"/prestamos/{prestamo['id']}/devolucion", None)] * 8
    )

    assert answers == {200: 1, 409: 7}
    assert library.sql("SELECT sum(monto) FROM multas").scalar() == 3 * settings.multa_por_dia


def test_the_same_isbn_enters_once(library: Library) -> None:
    body = {"titulo": "x", "isbn": "1234567890", "ano_publicacion": 1990, "autor_id": 1}

    assert at_once(library, [(BEA, "POST", "/libros", body)] * 8) == {201: 1, 409: 7}


def test_a_copy_is_not_added_to_a_book_that_is_going_away(library: Library) -> None:
    library.book("Rayuela", copies=0)
    library.book("Rayuela", copies=0)

    answers = at_once(library, [
        (BEA, "DELETE", "/libros/2", None),
        *((BEA, "POST", "/libros/2/ejemplares", {"codigo": f"n{n}"}) for n in range(7)),
    ])

    assert answers in ({204: 1, 404: 7}, {409: 1, 201: 7})


def test_mixed_traffic_on_one_work_keeps_the_rules(library: Library) -> None:
    libro = library.book(copies=2)
    obra = {"obra_id": libro["obra_id"]}
    loans = [library.lend(ejemplar, socio) for ejemplar, socio in ((1, 10), (2, 11))]

    answers = at_once(library, [
        *((socio, "POST", "/reservas", obra) for socio in MEMBERS),
        *((BEA, "POST", f"/prestamos/{loan['id']}/devolucion", None) for loan in loans),
        *((BEA, "PUT", "/libros/1", {"titulo": f"Título {n}"}) for n in range(3)),
        (BEA, "POST", "/libros/1/ejemplares", {"codigo": "nuevo"}),
        (BEA, "DELETE", "/ejemplares/2", None),
    ])

    assert not {status for status in answers if status >= 500}
    waiting, ready, usable, on_loan = library.sql(
        "SELECT (SELECT count(*) FROM reservas WHERE estado = 'en_cola'),"
        " (SELECT count(*) FROM reservas WHERE estado = 'lista'),"
        " (SELECT count(*) FROM ejemplares WHERE baja_en IS NULL),"
        " (SELECT count(*) FROM prestamos WHERE devuelto_en IS NULL)"
    ).one()
    assert waiting + ready == len(MEMBERS)
    assert ready == usable - on_loan


def test_books_that_swap_works_do_not_wait_for_each_other(library: Library) -> None:
    for titulo in ("A", "A", "A", "B", "B", "B"):
        library.book(titulo, copies=0)

    answers = at_once(
        library,
        [(BEA, "PUT", f"/libros/{n}", {"titulo": "B" if n <= 3 else "A"}) for n in range(1, 7)],
    )

    assert set(answers) <= {200, 409}


def test_more_people_than_connections_wait_for_their_turn(library: Library) -> None:
    crowd = 3 * CONNECTIONS

    assert at_once(library, [(BEA, "GET", "/prestamos", None)] * crowd) == {200: crowd}
