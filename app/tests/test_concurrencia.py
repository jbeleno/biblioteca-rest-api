"""Several people at the same time, each on their own connection."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app.tests.library import Json, Library


def at_once(library: Library, requests: list[tuple[str, str, Json | None]]) -> Counter[int]:
    """Fire every request together and count the answers by status."""
    start = Barrier(len(requests))

    def fire(request: tuple[str, str, Json | None]) -> int:
        method, path, body = request
        start.wait()
        return library.client.request(method, path, json=body).status_code

    with ThreadPoolExecutor(len(requests)) as pool:
        return Counter(pool.map(fire, requests))


@pytest.mark.parametrize("_", range(5))
def test_the_same_isbn_enters_once(library: Library, _: int) -> None:
    body = {"titulo": "x", "isbn": "1234567890", "ano_publicacion": 1990, "autor_id": 1}

    assert at_once(library, [("POST", "/libros", body)] * 8) == {201: 1, 409: 7}
