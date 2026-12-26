"""Loans, renewals, returns and fines."""
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.tests.library import ANA, LUIS, Library, code


def in_days(days: int) -> str:
    return (datetime.now(settings.zona_horaria).date() + timedelta(days=days)).isoformat()


def test_a_loan_takes_the_copy_off_the_shelf_until_it_returns(library: Library) -> None:
    libro = library.book("Rayuela", copies=2)
    assert (libro["ejemplares"], libro["disponibles"]) == (2, 2)

    prestamo = library.lend(1, ANA)

    assert (prestamo["titulo"], prestamo["codigo"]) == ("Rayuela", "1-0")
    assert (prestamo["vence_el"], prestamo["devuelto_en"]) == (in_days(14), None)
    assert library.call("GET", "/libros/1")["disponibles"] == 1
    assert code(library.lend(1, LUIS, status=409)) == "ejemplar_prestado"

    returned = library.give_back(prestamo["id"])

    assert returned["devuelto_en"]
    assert returned["multa"] is None
    assert library.call("GET", "/libros/1")["disponibles"] == 2
    assert code(library.give_back(prestamo["id"], status=409)) == "prestamo_devuelto"
    library.lend(1, LUIS)


def test_the_database_itself_refuses_a_second_open_loan(library: Library) -> None:
    library.book()
    library.lend(1, ANA)

    with pytest.raises(IntegrityError, match="uq_prestamos_abierto"):
        library.sql("INSERT INTO prestamos (ejemplar_id, socio_id, vence_el) VALUES (1, 3, now())")


@pytest.mark.parametrize(
    ("days", "amount"), [(1, "500.00"), (3, "1500.00"), (40, "20000.00"), (400, "20000.00")]
)
def test_a_late_return_is_fined_by_the_day_up_to_a_limit(
    library: Library, days: int, amount: str
) -> None:
    library.book()
    prestamo = library.lend(1, ANA)
    library.make_late(prestamo["id"], days)

    assert library.give_back(prestamo["id"])["multa"]["monto"] == amount


def test_returning_on_the_last_day_is_free(library: Library) -> None:
    library.book()
    prestamo = library.lend(1, ANA)
    library.make_late(prestamo["id"], 0)

    assert library.give_back(prestamo["id"])["multa"] is None


def test_whoever_is_late_or_owes_does_not_borrow_until_they_settle(library: Library) -> None:
    libro = library.book(copies=3)
    prestamo = library.lend(1, ANA)
    library.make_late(prestamo["id"], 2)

    assert code(library.lend(2, ANA, status=409)) == "prestamos_vencidos"
    renewal = f"/prestamos/{prestamo['id']}/renovacion"
    assert code(library.call("POST", renewal, by=ANA, status=409)) == "prestamos_vencidos"

    multa = library.give_back(prestamo["id"])["multa"]
    assert code(library.lend(2, ANA, status=409)) == "multas_pendientes"
    assert code(library.reserve(libro["obra_id"], ANA, status=409)) == "multas_pendientes"
    assert library.call("GET", "/multas?pendientes=true", by=ANA)["total"] == 1
    assert library.call("GET", "/multas?pendientes=true", by=LUIS)["total"] == 0

    assert library.call("POST", f"/multas/{multa['id']}/pago")["pagada_en"]
    assert code(library.call("POST", f"/multas/{multa['id']}/pago", status=409)) == "multa_pagada"
    library.lend(2, ANA)
    library.call("POST", "/multas/99/pago", status=404)


def test_a_renewal_counts_from_today_and_runs_out(library: Library) -> None:
    library.book()
    prestamo = library.lend(1, ANA)
    library.sql("UPDATE prestamos SET vence_el = vence_el - 10")
    path = f"/prestamos/{prestamo['id']}/renovacion"

    renewed = library.call("POST", path, by=ANA)

    assert (renewed["vence_el"], renewed["renovaciones"]) == (in_days(14), 1)
    library.call("POST", path)
    assert code(library.call("POST", path, by=ANA, status=409)) == "sin_renovaciones"


def test_no_renewal_while_somebody_waits(library: Library) -> None:
    libro = library.book()
    prestamo = library.lend(1, ANA)
    library.reserve(libro["obra_id"], LUIS)

    problem = library.call("POST", f"/prestamos/{prestamo['id']}/renovacion", by=ANA, status=409)

    assert code(problem) == "obra_reservada"


def test_a_member_has_a_limit_of_loans(library: Library) -> None:
    library.book(copies=settings.max_prestamos + 1)
    for ejemplar in range(1, settings.max_prestamos + 1):
        library.lend(ejemplar, ANA)

    problem = library.lend(settings.max_prestamos + 1, ANA, status=409)

    assert code(problem) == "cupo_de_prestamos"


def test_members_see_only_their_loans(library: Library) -> None:
    library.book(copies=3)
    own, other = library.lend(1, ANA), library.lend(2, LUIS)
    library.make_late(other["id"], 1)

    assert [p["id"] for p in library.call("GET", "/prestamos", by=ANA)["items"]] == [own["id"]]
    library.call("GET", f"/prestamos?socio_id={LUIS}", by=ANA, status=403)
    library.call("POST", f"/prestamos/{other['id']}/renovacion", by=ANA, status=404)
    assert library.call("GET", "/prestamos")["total"] == 2
    late = library.call("GET", f"/prestamos?vencidos=true&socio_id={LUIS}")["items"]
    assert [p["id"] for p in late] == [other["id"]]
    library.give_back(own["id"])
    assert library.call("GET", "/prestamos?abiertos=true")["total"] == 1


def test_a_retired_copy_keeps_its_history_and_is_not_lent(library: Library) -> None:
    libro = library.book()
    prestamo = library.lend(1, ANA)
    assert code(library.call("DELETE", "/ejemplares/1", status=409)) == "ejemplar_prestado"
    library.give_back(prestamo["id"])

    library.call("DELETE", "/ejemplares/1", status=204)
    library.call("DELETE", "/ejemplares/1", status=204)

    assert library.call("GET", "/libros/1/ejemplares")["items"][0]["baja_en"]
    assert library.call("GET", "/libros/1")["ejemplares"] == 0
    assert library.call("GET", "/prestamos")["total"] == 1
    assert code(library.lend(1, ANA, status=409)) == "ejemplar_de_baja"
    assert code(library.reserve(libro["obra_id"], ANA, status=409)) == "sin_ejemplares"


def test_what_does_not_exist(library: Library) -> None:
    library.book()

    assert code(library.lend(99, ANA, status=404)) == "ejemplar_no_encontrado"
    assert code(library.lend(1, 99, status=404)) == "socio_no_encontrado"
    library.give_back(99, status=404)
    library.call("GET", "/libros/99/ejemplares", status=404)
    repeated = library.call("POST", "/libros/1/ejemplares", {"codigo": "1-0"}, status=409)
    assert code(repeated) == "codigo_repetido"


def test_a_loan_returned_late_blocks_even_while_the_member_is_being_checked(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    library.book(copies=2)
    prestamo = library.lend(1, ANA)
    library.make_late(prestamo["id"], 1)

    def returned_just_now() -> date:
        monkeypatch.undo()
        library.give_back(prestamo["id"])
        return datetime.now(settings.zona_horaria).date()

    monkeypatch.setattr("app.circulacion.members.today", returned_just_now)

    assert code(library.lend(2, ANA, status=409)) == "multas_pendientes"
