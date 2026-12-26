"""Reservations: a turn for any copy of a work, first come, first served."""
from sqlalchemy import Select, case, exists, func, select
from sqlalchemy.orm import Session, aliased, joinedload, with_expression

from app.circulacion.members import lock_member, require_good_standing, whose
from app.circulacion.queue import close, share_out, take_turn
from app.config import settings
from app.errors import DomainError, NotFound, conflicts
from app.models import Ejemplar, EstadoReserva, Libro, Prestamo, Reserva, Socio
from app.models.circulacion import LIVE

_ahead = aliased(Reserva)
_in_front = (
    select(func.count())
    .where(
        _ahead.obra_id == Reserva.obra_id,
        _ahead.estado == EstadoReserva.EN_COLA,
        _ahead.id < Reserva.id,
    )
    .correlate(Reserva)
    .scalar_subquery()
)
RESERVATION_DETAILS = (
    joinedload(Reserva.obra),
    with_expression(
        Reserva.posicion, case((Reserva.estado == EstadoReserva.EN_COLA, _in_front + 1))
    ),
)


def list_reservations(
    caller: Socio, socio_id: int | None, obra_id: int | None, estado: EstadoReserva | None
) -> Select[Reserva]:
    found = select(Reserva).order_by(Reserva.id)
    owner = whose(caller, socio_id)
    if owner is not None:
        found = found.where(Reserva.socio_id == owner)
    if obra_id is not None:
        found = found.where(Reserva.obra_id == obra_id)
    return found.where(Reserva.estado == estado) if estado else found


def reserve(db: Session, obra_id: int, socio_id: int) -> Reserva:
    lock_member(db, socio_id)
    require_good_standing(db, socio_id)
    live = select(func.count()).where(Reserva.socio_id == socio_id, LIVE)
    if db.scalars(live).one() >= settings.max_reservas:
        raise DomainError("cupo_de_reservas", f"El socio ya tiene {settings.max_reservas} reservas")
    take_turn(db, obra_id)
    _require_copies(db, obra_id)
    _require_not_borrowed(db, obra_id, socio_id)

    reserva = Reserva(obra_id=obra_id, socio_id=socio_id, estado=EstadoReserva.EN_COLA)
    repeated = DomainError("reserva_repetida", "El socio ya tiene una reserva de esta obra")
    with conflicts(db, uq_reservas_viva=repeated):
        db.add(reserva)
    share_out(db, obra_id)
    return db.get_one(Reserva, reserva.id, options=RESERVATION_DETAILS, populate_existing=True)


def cancel(db: Session, reserva_id: int, caller: Socio) -> None:
    reserva = db.get(Reserva, reserva_id)
    if reserva is None or not (caller.es_bibliotecario or reserva.socio_id == caller.id):
        raise NotFound("reserva_no_encontrada", f"Reserva con ID {reserva_id} no encontrada")
    take_turn(db, reserva.obra_id)
    db.refresh(reserva)
    if reserva.estado not in (EstadoReserva.EN_COLA, EstadoReserva.LISTA):
        raise DomainError("reserva_cerrada", f"La reserva {reserva_id} ya está {reserva.estado}")
    close(reserva, EstadoReserva.CANCELADA)
    share_out(db, reserva.obra_id)


def _require_copies(db: Session, obra_id: int) -> None:
    usable = exists().where(
        Ejemplar.libro_id == Libro.id, Libro.obra_id == obra_id, Ejemplar.baja_en.is_(None)
    )
    if not db.scalar(select(usable)):
        raise DomainError("sin_ejemplares", "La biblioteca no tiene ejemplares de esta obra")


def _require_not_borrowed(db: Session, obra_id: int, socio_id: int) -> None:
    borrowed = exists().where(
        Prestamo.socio_id == socio_id,
        Prestamo.devuelto_en.is_(None),
        Prestamo.ejemplar_id == Ejemplar.id,
        Ejemplar.libro_id == Libro.id,
        Libro.obra_id == obra_id,
    )
    if db.scalar(select(borrowed)):
        raise DomainError("obra_ya_prestada", "El socio ya tiene un ejemplar de esta obra")
