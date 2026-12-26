"""Shorthand to tell what happens in the library from a test."""
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import Sesion
from app.socios.security import hash_token

PASSWORD = "una clave larga"
BEA = 1  # the librarian
ANA = 2  # a member
type Json = dict[str, Any]


class Library:
    def __init__(self, db: Session, client: TestClient) -> None:
        self.db = db
        self.client = client
        self._isbn = 9780000000000

    def call(
        self, method: str, path: str, body: Json | None = None, *, by: int = BEA, status: int = 200
    ) -> Json:
        """One request by a member, checking the status. Returns the JSON."""
        response = self.client.request(method, path, json=body, headers=self.headers(by))
        assert response.status_code == status, response.text
        answer: Json = response.json() if response.content else {}
        return answer

    def headers(self, socio_id: int) -> dict[str, str]:
        token = f"token-{socio_id}"
        if self.db.get(Sesion, hash_token(token)) is None:
            self.sql(
                "INSERT INTO sesiones VALUES (:hash, :socio, now() + interval '1 hour')",
                hash=hash_token(token), socio=socio_id,
            )
        return {"Authorization": f"Bearer {token}"}

    def book(self, titulo: str = "Rayuela", **fields: Any) -> Json:
        self._isbn += 1
        body = {"titulo": titulo, "isbn": str(self._isbn), "ano_publicacion": 1963, "autor_id": 1}
        return self.call("POST", "/libros", body | fields, status=201)

    def sql(self, statement: str, **values: Any) -> Any:
        return self.db.execute(text(statement), values)


def code(problem: Json) -> str:
    return str(problem["type"]).removeprefix("urn:biblioteca:")
