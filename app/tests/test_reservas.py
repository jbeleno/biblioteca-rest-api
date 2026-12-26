"""The queue of each work."""
import pytest

from app import cli
from app.config import settings
from app.tests.library import ANA, EVA, LUIS, Library, code


def places(library: Library) -> dict[int, tuple[str, int | None, int | None]]:
    """State, place and copy of every reservation, by member."""
    found = library.call("GET", "/reservas?limit=100")["items"]
    return {r["socio_id"]: (r["estado"], r["posicion"], r["ejemplar_id"]) for r in found}


def test_the_copy_that_returns_goes_to_the_first_in_the_queue(library: Library) -> None:
    libro = library.book()
    prestamo = library.lend(1, ANA)
    library.reserve(libro["obra_id"], LUIS)
    library.reserve(libro["obra_id"], EVA)
    assert places(library) == {LUIS: ("en_cola", 1, None), EVA: ("en_cola", 2, None)}

    library.give_back(prestamo["id"])

    assert places(library) == {LUIS: ("lista", None, 1), EVA: ("en_cola", 1, None)}
    assert library.call("GET", "/libros/1")["disponibles"] == 0
    assert code(library.lend(1, EVA, status=409)) == "ejemplar_apartado"
    library.lend(1, LUIS)
    assert places(library)[LUIS] == ("cumplida", None, None)


def test_any_edition_of_the_work_serves(library: Library) -> None:
    old, new = library.book("Rayuela"), library.book("Rayuela")
    first = library.lend(1, ANA)
    library.lend(2, LUIS)

    library.reserve(new["obra_id"], EVA)
    library.give_back(first["id"])

    assert places(library)[EVA] == ("lista", None, 1)
    assert library.call("GET", f"/libros/{old['id']}")["disponibles"] == 0


def test_a_free_copy_is_set_aside_at_once(library: Library) -> None:
    libro = library.book(copies=2)

    reserva = library.reserve(libro["obra_id"], ANA)

    assert (reserva["estado"], reserva["ejemplar_id"], reserva["titulo"]) == ("lista", 1, "Rayuela")
    assert library.call("GET", "/libros/1")["disponibles"] == 1
    library.lend(2, ANA)
    assert library.call("GET", "/libros/1")["disponibles"] == 1


def test_an_unclaimed_turn_passes_to_the_next(library: Library) -> None:
    libro = library.book()
    for socio in (ANA, LUIS):
        library.reserve(libro["obra_id"], socio)
    library.sql("UPDATE reservas SET lista_hasta = now() WHERE estado = 'lista'")

    assert library.call("GET", "/libros/1")["disponibles"] == 0
    assert code(library.lend(1, EVA, status=409)) == "ejemplar_apartado"
    library.lend(1, LUIS)


def test_the_console_moves_the_queues_nobody_touches(
    library: Library, capsys: pytest.CaptureFixture[str]
) -> None:
    libro = library.book()
    for socio in (ANA, LUIS):
        library.reserve(libro["obra_id"], socio)
    library.sql("UPDATE reservas SET lista_hasta = now() WHERE estado = 'lista'")

    cli.main(["caducar"])

    assert "caducadas: 1" in capsys.readouterr().out
    assert places(library) == {ANA: ("caducada", None, None), LUIS: ("lista", None, 1)}


def test_cancelling_gives_the_turn_away(library: Library) -> None:
    libro = library.book()
    first = library.reserve(libro["obra_id"], ANA)
    library.reserve(libro["obra_id"], LUIS)
    path = f"/reservas/{first['id']}"

    library.call("DELETE", path, by=LUIS, status=404)
    library.call("DELETE", path, by=ANA, status=204)

    assert places(library) == {ANA: ("cancelada", None, None), LUIS: ("lista", None, 1)}
    assert code(library.call("DELETE", path, by=ANA, status=409)) == "reserva_cerrada"


def test_a_new_copy_serves_the_queue_and_a_retired_one_returns_the_turn(library: Library) -> None:
    libro = library.book()
    library.lend(1, ANA)
    library.reserve(libro["obra_id"], LUIS)

    library.call("POST", "/libros/1/ejemplares", {"codigo": "nuevo"}, status=201)
    assert places(library)[LUIS] == ("lista", None, 2)

    library.call("DELETE", "/ejemplares/2", status=204)
    assert places(library)[LUIS] == ("en_cola", 1, None)


def test_one_turn_per_work_and_a_limit_of_works(library: Library) -> None:
    works = [library.book(f"Obra {n}")["obra_id"] for n in range(settings.max_reservas + 1)]
    for obra in works[:-1]:
        library.reserve(obra, ANA)
    assert code(library.reserve(works[-1], ANA, status=409)) == "cupo_de_reservas"

    library.reserve(works[0], LUIS)
    assert code(library.reserve(works[0], LUIS, status=409)) == "reserva_repetida"


def test_nobody_reserves_what_they_have_at_home(library: Library) -> None:
    libro = library.book()
    library.lend(1, ANA)

    assert code(library.reserve(libro["obra_id"], ANA, status=409)) == "obra_ya_prestada"
    assert code(library.reserve(99, ANA, status=404)) == "obra_no_encontrada"


def test_only_librarians_reserve_for_others(library: Library) -> None:
    libro = library.book()
    body = {"obra_id": libro["obra_id"], "socio_id": LUIS}

    library.call("POST", "/reservas", body, by=ANA, status=403)
    assert library.call("POST", "/reservas", body, status=201)["socio_id"] == LUIS
    query = f"/reservas?obra_id={libro['obra_id']}&estado=lista"
    assert library.call("GET", query)["total"] == 1
    assert library.call("GET", query, by=ANA)["total"] == 0
