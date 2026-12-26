"""Copies, loans, reservations and fines."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.circulacion import copies, fines, loans, reservations
from app.circulacion.fines import FINE_DETAILS
from app.circulacion.loans import LOAN_DETAILS
from app.circulacion.members import whose
from app.circulacion.reservations import RESERVATION_DETAILS
from app.circulacion.schemas import (
    EjemplarCreate,
    EjemplarResponse,
    MultaResponse,
    PrestamoCreate,
    PrestamoResponse,
    ReservaCreate,
    ReservaResponse,
)
from app.common import Listing, OptionalId, Page, PathId, paginate
from app.database import Db
from app.errors import problems
from app.models import EstadoReserva
from app.socios.auth import Librarian, Member, librarian

router = APIRouter(responses=problems(422))
staff = [Depends(librarian)]
Flag = Annotated[bool, Query()]


@router.get(
    "/libros/{libro_id}/ejemplares", response_model=Listing[EjemplarResponse],
    responses=problems(404), tags=["Ejemplares"],
)
def list_copies(db: Db, libro_id: PathId, page: Page) -> dict[str, object]:
    return paginate(db, copies.list_copies(db, libro_id), page)


@router.post(
    "/libros/{libro_id}/ejemplares", response_model=EjemplarResponse,
    status_code=status.HTTP_201_CREATED, dependencies=staff,
    responses=problems(400, 401, 403, 404, 409), tags=["Ejemplares"],
)
def add_copy(db: Db, libro_id: PathId, ejemplar: EjemplarCreate) -> object:
    return copies.add_copy(db, libro_id, ejemplar)


@router.delete(
    "/ejemplares/{ejemplar_id}", status_code=status.HTTP_204_NO_CONTENT,
    dependencies=staff, responses=problems(401, 403, 404, 409), tags=["Ejemplares"],
)
def retire_copy(db: Db, ejemplar_id: PathId) -> None:
    """Lo da de baja: deja de prestarse y conserva su historial."""
    copies.retire_copy(db, ejemplar_id)


@router.post(
    "/prestamos", response_model=PrestamoResponse, status_code=status.HTTP_201_CREATED,
    dependencies=staff, responses=problems(400, 401, 403, 404, 409), tags=["Préstamos"],
)
def lend(db: Db, prestamo: PrestamoCreate) -> object:
    return loans.lend(db, prestamo)


@router.get(
    "/prestamos", response_model=Listing[PrestamoResponse],
    responses=problems(401, 403), tags=["Préstamos"],
)
def list_loans(
    db: Db, caller: Member, page: Page,
    socio_id: OptionalId = None, abiertos: Flag = False, vencidos: Flag = False,
) -> dict[str, object]:
    """Un socio ve los suyos; un bibliotecario, todos."""
    return paginate(db, loans.list_loans(caller, socio_id, abiertos, vencidos), page, LOAN_DETAILS)


@router.post(
    "/prestamos/{prestamo_id}/renovacion", response_model=PrestamoResponse,
    responses=problems(401, 404, 409), tags=["Préstamos"],
)
def renew(db: Db, caller: Member, prestamo_id: PathId) -> object:
    return loans.renew(db, prestamo_id, caller)


@router.post(
    "/prestamos/{prestamo_id}/devolucion", response_model=PrestamoResponse,
    responses=problems(401, 403, 404, 409), tags=["Préstamos"],
)
def give_back(db: Db, caller: Librarian, prestamo_id: PathId) -> object:
    """Si llega tarde, la respuesta trae la multa."""
    return loans.give_back(db, prestamo_id, caller)


@router.post(
    "/reservas", response_model=ReservaResponse, status_code=status.HTTP_201_CREATED,
    responses=problems(400, 401, 403, 404, 409), tags=["Reservas"],
)
def reserve(db: Db, caller: Member, reserva: ReservaCreate) -> object:
    """Con un ejemplar libre queda `lista` en el acto; si no, `en_cola`."""
    return reservations.reserve(db, reserva.obra_id, whose(caller, reserva.socio_id) or caller.id)


@router.get(
    "/reservas", response_model=Listing[ReservaResponse],
    responses=problems(401, 403), tags=["Reservas"],
)
def list_reservations(
    db: Db, caller: Member, page: Page,
    socio_id: OptionalId = None, obra_id: OptionalId = None, estado: EstadoReserva | None = None,
) -> dict[str, object]:
    """Un socio ve las suyas; un bibliotecario, todas."""
    found = reservations.list_reservations(caller, socio_id, obra_id, estado)
    return paginate(db, found, page, RESERVATION_DETAILS)


@router.delete(
    "/reservas/{reserva_id}", status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(401, 404, 409), tags=["Reservas"],
)
def cancel(db: Db, caller: Member, reserva_id: PathId) -> None:
    reservations.cancel(db, reserva_id, caller)


@router.get(
    "/multas", response_model=Listing[MultaResponse],
    responses=problems(401, 403), tags=["Multas"],
)
def list_fines(
    db: Db, caller: Member, page: Page, socio_id: OptionalId = None, pendientes: Flag = False
) -> dict[str, object]:
    """Un socio ve las suyas; un bibliotecario, todas."""
    return paginate(db, fines.list_fines(caller, socio_id, pendientes), page, FINE_DETAILS)


@router.post(
    "/multas/{multa_id}/pago", response_model=MultaResponse,
    dependencies=staff, responses=problems(401, 403, 404, 409), tags=["Multas"],
)
def pay_fine(db: Db, multa_id: PathId) -> object:
    return fines.pay_fine(db, multa_id)
