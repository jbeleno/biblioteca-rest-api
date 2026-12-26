"""Domain errors and how every failure is answered: RFC 9457 problem details."""
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import DataError, IntegrityError, OperationalError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class DomainError(Exception):
    """A rule of the library said no. ``code`` is what a client should branch on."""

    status = HTTPStatus.CONFLICT

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


class NotFound(DomainError):
    status = HTTPStatus.NOT_FOUND


class InvalidRequest(DomainError):
    status = HTTPStatus.BAD_REQUEST


class Forbidden(DomainError):
    status = HTTPStatus.FORBIDDEN


class Unauthenticated(DomainError):
    status = HTTPStatus.UNAUTHORIZED


class FieldProblem(BaseModel):
    campo: str
    mensaje: str


class Problem(BaseModel):
    """RFC 9457"""

    type: str = Field(examples=["urn:biblioteca:libro_no_encontrado"])
    title: str = Field(examples=["Not Found"])
    status: int = Field(examples=[404])
    detail: str = Field(examples=["Libro con ID 999 no encontrado"])
    errores: list[FieldProblem] | None = Field(None, description="Solo en los 422")


def problems(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """The ``responses`` of a route, for OpenAPI"""
    return {
        status: {
            "model": Problem,
            "description": HTTPStatus(status).phrase,
            "content": {"application/problem+json": {}},
        }
        for status in statuses
    }


@contextmanager
def conflicts(db: Session, **by_constraint: DomainError) -> Iterator[None]:
    """Flush and turn the violation of a known constraint into its domain error."""
    try:
        yield
        db.flush()
    except IntegrityError as error:
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint in by_constraint:
            raise by_constraint[constraint] from error
        raise


def install_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(DataError, _unstorable_error)
    app.add_exception_handler(OperationalError, _database_error)
    app.add_exception_handler(Exception, _unexpected_error)


def _problem(status: int, code: str, detail: str, **extra: Any) -> JSONResponse:
    title = HTTPStatus(status).phrase
    body = {"type": f"urn:biblioteca:{code}", "title": title, "status": status, "detail": detail}
    headers = {"WWW-Authenticate": "Bearer"} if status == HTTPStatus.UNAUTHORIZED else None
    return JSONResponse(body | extra, status, headers, media_type="application/problem+json")


async def _domain_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, DomainError)
    return _problem(error.status, error.code, error.detail)


async def _http_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HTTPException)
    code = HTTPStatus(error.status_code).name.lower()
    response = _problem(error.status_code, code, str(error.detail))
    response.headers.update(error.headers or {})
    return response


async def _validation_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    found = [
        {
            "campo": ".".join(str(part) for part in problem["loc"][1:]) or str(problem["loc"][0]),
            "mensaje": problem["msg"].removeprefix("Value error, "),
        }
        for problem in error.errors()
    ]
    detail = "; ".join(f"{problem['campo']}: {problem['mensaje']}" for problem in found)
    return _problem(422, "datos_invalidos", detail, errores=found)


async def _unstorable_error(_: Request, __: Exception) -> JSONResponse:
    return _problem(422, "datos_invalidos", "La base de datos no admite alguno de los valores")


async def _database_error(request: Request, error: Exception) -> JSONResponse:
    logger.error("%s %s: %s", request.method, request.url.path, error)
    detail = "La base de datos no responde o está ocupada. Vuelve a intentarlo."
    return _problem(503, "base_no_disponible", detail)


async def _unexpected_error(_: Request, __: Exception) -> JSONResponse:
    """The server logs the error by itself: Starlette raises it again after answering."""
    return _problem(500, "error_interno", "Error interno. Vuelve a intentarlo.")
