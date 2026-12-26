"""Sessions, roles and who may do what."""
import io
import re
from concurrent.futures import Future, ThreadPoolExecutor, wait

import pytest
from fastapi.testclient import TestClient

from app import cli
from app.database import SessionLocal, connect
from app.socios.security import new_token
from app.tests.library import ANA, PASSWORD, Library, code

NEW = {"nombre": "Zoe Núñez", "email": "ZOE@Example.com", "clave": "otra clave larga"}


def log_in(client: TestClient, email: str, password: str, status: int = 200) -> dict[str, str]:
    response = client.post("/token", data={"username": email, "password": password})
    assert response.status_code == status, response.text
    return {"Authorization": f"Bearer {response.json().get('access_token')}"}


def test_a_session_lasts_until_it_is_closed(client: TestClient) -> None:
    session = log_in(client, " Bea@Example.com ", PASSWORD)

    assert client.get("/socios/yo", headers=session).json()["rol"] == "bibliotecario"
    assert client.delete("/token", headers=session).status_code == 204
    assert client.get("/socios/yo", headers=session).status_code == 401


def test_an_expired_session_is_useless_and_goes_away(library: Library) -> None:
    session = log_in(library.client, "bea@example.com", PASSWORD)
    library.sql("UPDATE sesiones SET vence_en = now() - interval '1 second'")

    response = library.client.get("/socios/yo", headers=session)

    assert (response.status_code, response.headers["www-authenticate"]) == (401, "Bearer")
    log_in(library.client, "bea@example.com", PASSWORD)
    assert library.sql("SELECT count(*) FROM sesiones").scalar() == 1


def test_a_wrong_password_and_an_unknown_email_look_the_same(client: TestClient) -> None:
    answers = [
        client.post("/token", data={"username": email, "password": "no es la clave"})
        for email in ("bea@example.com", "nadie@example.com")
    ]

    assert [answer.status_code for answer in answers] == [401, 401]
    assert answers[0].json() == answers[1].json()


def test_an_email_that_postgresql_cannot_hold_is_a_wrong_request(client: TestClient) -> None:
    assert log_in(client, "bea\x00@example.com", PASSWORD, 422)


def test_neither_passwords_nor_tokens_are_stored(library: Library) -> None:
    created = library.call("POST", "/socios", NEW, status=201)
    session = log_in(library.client, "zoe@example.com", NEW["clave"])

    stored = library.sql("SELECT s::text || t::text FROM socios s JOIN sesiones t ON true").all()

    assert "clave" not in created
    assert created["email"] == "zoe@example.com"
    assert NEW["clave"] not in str(stored)
    assert session["Authorization"].removeprefix("Bearer ") not in str(stored)


def test_changing_the_password_closes_every_session(library: Library) -> None:
    client = library.client
    session = log_in(client, "socio2@example.com", PASSWORD)
    other = log_in(client, "socio2@example.com", PASSWORD)
    change = {"clave_actual": "no es la clave", "clave_nueva": "una clave nueva"}
    wrong = client.put("/socios/yo/clave", json=change, headers=session)
    assert code(wrong.json()) == "clave_incorrecta"

    change["clave_actual"] = PASSWORD
    assert client.put("/socios/yo/clave", json=change, headers=session).status_code == 204

    assert client.get("/socios/yo", headers=other).status_code == 401
    log_in(client, "socio2@example.com", PASSWORD, status=401)
    log_in(client, "socio2@example.com", "una clave nueva")


def test_a_session_opened_while_the_password_changes_does_not_survive(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers = library.headers(ANA)
    change = {"clave_actual": PASSWORD, "clave_nueva": "otra clave larga"}

    with ThreadPoolExecutor(1) as pool:

        def change_password() -> int:
            return library.client.put("/socios/yo/clave", json=change, headers=headers).status_code

        def token_after_the_old_password() -> tuple[str, bytes]:
            changing.append(pool.submit(change_password))
            wait(changing, timeout=1)
            return new_token()

        changing: list[Future[int]] = []
        monkeypatch.setattr("app.socios.service.new_token", token_after_the_old_password)
        log_in(library.client, "socio2@example.com", PASSWORD)

    assert changing[0].result() == 204
    assert library.sql("SELECT count(*) FROM sesiones").scalar() == 0


def test_the_email_is_unique_whatever_its_case(library: Library) -> None:
    problem = library.call("POST", "/socios", NEW | {"email": "BEA@example.com"}, status=409)

    assert code(problem) == "email_repetido"


@pytest.mark.parametrize("field", [{"email": "zoe"}, {"clave": "corta"}, {"rol": "jefe"}])
def test_wrong_accounts_are_rejected(library: Library, field: dict[str, str]) -> None:
    library.call("POST", "/socios", NEW | field, status=422)


def test_members_are_searched_by_name_and_email(library: Library) -> None:
    library.call("POST", "/socios", NEW, status=201)

    for text_ in ("nunez", "zoe@"):
        assert library.call("GET", f"/socios?buscar={text_}")["total"] == 1


STAFF_ONLY = [
    ("POST", "/autores"), ("POST", "/libros"), ("PUT", "/libros/1"), ("DELETE", "/libros/1"),
    ("POST", "/libros/1/ejemplares"), ("DELETE", "/ejemplares/1"), ("GET", "/socios"),
    ("POST", "/socios"), ("POST", "/prestamos"), ("POST", "/prestamos/1/devolucion"),
    ("POST", "/multas/1/pago"),
]
MEMBERS = [
    ("GET", "/socios/yo"), ("PUT", "/socios/yo/clave"), ("DELETE", "/token"),
    ("GET", "/prestamos"), ("GET", "/multas"),
    ("POST", "/prestamos/1/renovacion"), ("GET", "/reservas"), ("POST", "/reservas"),
    ("DELETE", "/reservas/1"),
]
PUBLIC = [
    ("GET", "/health"), ("GET", "/libros"), ("GET", "/libros/buscar"), ("GET", "/libros/1"),
    ("GET", "/libros/1/ejemplares"), ("GET", "/autores"), ("POST", "/token"),
]


@pytest.mark.parametrize(("method", "path"), STAFF_ONLY)
def test_only_librarians(library: Library, method: str, path: str) -> None:
    library.call(method, path, {}, by=ANA, status=403)


@pytest.mark.parametrize(("method", "path"), STAFF_ONLY + MEMBERS)
def test_nothing_private_without_a_session(client: TestClient, method: str, path: str) -> None:
    for headers in ({}, {"Authorization": "Bearer inventado"}):
        assert client.request(method, path, json={}, headers=headers).status_code == 401


def test_no_route_is_left_out_of_the_lists_above(client: TestClient) -> None:
    routes = {
        (method.upper(), re.sub("{.*?}", "1", path))
        for path, methods in client.get("/openapi.json").json()["paths"].items()
        for method in methods
    }

    assert routes == set(STAFF_ONLY + MEMBERS + PUBLIC)


def test_the_first_librarian_comes_from_the_console(
    library: Library, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def run(password: str) -> None:
        monkeypatch.setattr("sys.stdin", io.StringIO(password + "\n"))
        cli.main(["bibliotecario", "Zoe", "zoe@example.com"])

    with pytest.raises(SystemExit, match="clave"):
        run("corta")
    run("clave de consola")
    with pytest.raises(SystemExit, match="Ya hay un socio"):
        run("clave de consola")

    log_in(library.client, "zoe@example.com", "clave de consola")
    assert "zoe@example.com creado" in capsys.readouterr().out


def test_health_fails_when_the_database_does(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.get("/health").json()["status"] == "healthy"

    nowhere = connect("postgresql://postgres@/postgres?host=/nowhere")
    monkeypatch.setitem(SessionLocal.kw, "bind", nowhere)
    response = client.get("/health")

    assert (response.status_code, response.json()["type"]) == (
        503, "urn:biblioteca:base_no_disponible"
    )
