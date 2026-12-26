"""The published contract."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.tests.library import BEA, Library

OPERATIONS = [
    pytest.param(operation, id=f"{method.upper()} {path}")
    for path, methods in app.openapi()["paths"].items()
    for method, operation in methods.items()
]


@pytest.mark.parametrize("operation", OPERATIONS)
def test_every_error_is_described_as_a_problem(operation: dict[str, dict[str, object]]) -> None:
    errors = {status: r for status, r in operation["responses"].items() if status >= "400"}

    assert ("requestBody" in operation) <= ("400" in errors)
    for response in errors.values():
        assert "#/components/schemas/Problem" in str(response)
        assert "application/problem+json" in str(response)


def test_the_example_of_each_body_is_accepted(library: Library) -> None:
    schemas = app.openapi()["components"]["schemas"]
    for path in ("/autores", "/libros", "/libros/1/ejemplares", "/socios", "/prestamos"):
        template = path.replace("/1/", "/{libro_id}/")
        body = app.openapi()["paths"][template]["post"]["requestBody"]["content"]
        name = body["application/json"]["schema"]["$ref"].rsplit("/", 1)[1]
        fields = schemas[name]["properties"].items()
        example = {key: field["examples"][0] for key, field in fields if "examples" in field}
        library.call("POST", path, example, status=201)


def test_a_body_that_cannot_be_read_is_a_bad_request(library: Library) -> None:
    headers = library.headers(BEA) | {"Content-Type": "application/json"}
    response = library.client.post("/libros", content=b"\xff", headers=headers)

    assert response.status_code == 400
    assert response.json()["type"] == "urn:biblioteca:bad_request"


def test_unknown_routes_and_methods_answer_like_the_rest(client: TestClient) -> None:
    for method, path, status in (("GET", "/nada", 404), ("PATCH", "/libros", 405)):
        response = client.request(method, path)
        assert response.json()["status"] == response.status_code == status
        assert response.headers["content-type"] == "application/problem+json"


def test_an_unexpected_error_does_not_leak_its_cause(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*_: object) -> None:
        raise RuntimeError("secreto")

    monkeypatch.setattr("app.catalogo.service.filter_libros", explode)
    response = TestClient(app, raise_server_exceptions=False).get("/libros")

    assert response.status_code == 500
    assert response.json()["type"] == "urn:biblioteca:error_interno"
    assert "secreto" not in response.text


def test_the_sample_data_loads(db: Session, client: TestClient) -> None:
    script = Path("app/data/seed.sql").read_text(encoding="utf-8")
    db.connection().connection.cursor().execute(script)

    assert client.get("/libros").json()["total"] == 96
    found = client.get("/libros/buscar?titulo=rebelion en la granja").json()["items"]
    assert [(libro["autor"]["nombre"], libro["disponibles"]) for libro in found] == [
        ("George Orwell", 2)
    ]
