"""Shorthand to tell what happens in the library from a test."""
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

type Json = dict[str, Any]


class Library:
    def __init__(self, db: Session, client: TestClient) -> None:
        self.db = db
        self.client = client
        self._isbn = 9780000000000

    def call(self, method: str, path: str, body: Json | None = None, *, status: int = 200) -> Json:
        """One request, checking its status. Returns the JSON."""
        response = self.client.request(method, path, json=body)
        assert response.status_code == status, response.text
        answer: Json = response.json() if response.content else {}
        return answer

    def book(self, titulo: str = "Rayuela", **fields: Any) -> Json:
        self._isbn += 1
        body = {"titulo": titulo, "isbn": str(self._isbn), "ano_publicacion": 1963, "autor_id": 1}
        return self.call("POST", "/libros", body | fields, status=201)

    def sql(self, statement: str, **values: Any) -> Any:
        return self.db.execute(text(statement), values)


def code(problem: Json) -> str:
    return str(problem["type"]).removeprefix("urn:biblioteca:")
