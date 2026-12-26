"""Several people at the same time, each on their own connection."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app.tests.library import BEA, Json, Library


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


def test_the_same_isbn_enters_once(library: Library) -> None:
    body = {"titulo": "x", "isbn": "1234567890", "ano_publicacion": 1990, "autor_id": 1}

    assert at_once(library, [(BEA, "POST", "/libros", body)] * 8) == {201: 1, 409: 7}
