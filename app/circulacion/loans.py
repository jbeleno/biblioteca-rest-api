"""Lending, renewing and returning."""
from datetime import timedelta

from sqlalchemy import Select, exists, func, select
from sqlalchemy.orm import Session, joinedload

from app.circulacion.copies import lock_copy
from app.circulacion.members import (
    count_open_loans,
    lock_member,
    require_good_standing,
    today,
    whose,
)
from app.circulacion.queue import close, share_out
from app.circulacion.schemas import PrestamoCreate
from app.config import settings
from app.errors import DomainError, NotFound, conflicts
from app.models import Ejemplar, EstadoReserva, Libro, Multa, Prestamo, Reserva, Socio
from app.models.circulacion import LIVE

LOAN_DETAILS = (
    joinedload(Prestamo.ejemplar).joinedload(Ejemplar.libro).joinedload(Libro.obra),
    joinedload(Prestamo.multa),
)


def list_loans(
    caller: Socio, socio_id: int | None, abiertos: bool, vencidos: bool
) -> Select[Prestamo]:
    """By id, or the ones due first when only the open ones are asked for."""
    found = select(Prestamo)
    owner = whose(caller, socio_id)
    if owner is not None:
        found = found.where(Prestamo.socio_id == owner)
    if vencidos:
        found = found.where(Prestamo.vence_el < today())
    if not (abiertos or vencidos):
        return found.order_by(Prestamo.id)
    return found.where(Prestamo.devuelto_en.is_(None)).order_by(Prestamo.vence_el, Prestamo.id)


def lend(db: Session, data: PrestamoCreate) -> Prestamo:
    lock_member(db, data.socio_id)
    require_good_standing(db, data.socio_id)
    if count_open_loans(db, data.socio_id) >= settings.max_prestamos:
        raise DomainError(
            "cupo_de_prestamos", f"El socio {data.socio_id} ya tiene {settings.max_prestamos}"
        )
    copy = lock_copy(db, data.ejemplar_id)
    _require_lendable(db, copy, data.socio_id)

    prestamo = Prestamo(
        ejemplar_id=copy.id,
        socio_id=data.socio_id,
        vence_el=today() + timedelta(days=settings.dias_prestamo),
    )
    with conflicts(db, uq_prestamos_abierto=_already_lent(copy.id)):
        db.add(prestamo)
    turn = db.scalar(
        select(Reserva).where(
            Reserva.obra_id == copy.libro.obra_id, Reserva.socio_id == data.socio_id, LIVE
        )
    )
    if turn is not None:
        close(turn, EstadoReserva.CUMPLIDA)
        share_out(db, copy.libro.obra_id)
    db.flush()
    return db.get_one(Prestamo, prestamo.id, options=LOAN_DETAILS, populate_existing=True)


def renew(db: Session, prestamo_id: int, caller: Socio) -> Prestamo:
    prestamo = _open_loan(db, prestamo_id, caller)
    require_good_standing(db, prestamo.socio_id)
    if prestamo.renovaciones >= settings.max_renovaciones:
        raise DomainError("sin_renovaciones", f"El préstamo {prestamo_id} ya no se puede renovar")
    awaited = exists().where(
        Reserva.obra_id == prestamo.ejemplar.libro.obra_id,
        Reserva.estado == EstadoReserva.EN_COLA,
    )
    if db.scalar(select(awaited)):
        raise DomainError("obra_reservada", "Otra persona espera esta obra: no se puede renovar")
    prestamo.renovaciones += 1
    prestamo.vence_el = today() + timedelta(days=settings.dias_prestamo)
    db.flush()
    return prestamo


def give_back(db: Session, prestamo_id: int, caller: Socio) -> Prestamo:
    prestamo = _open_loan(db, prestamo_id, caller)
    days_late = (today() - prestamo.vence_el).days
    prestamo.devuelto_en = func.clock_timestamp()
    amount = min(days_late * settings.multa_por_dia, settings.multa_maxima)
    if amount > 0:
        db.add(Multa(prestamo_id=prestamo_id, monto=amount))
    share_out(db, prestamo.ejemplar.libro.obra_id)
    return db.get_one(Prestamo, prestamo_id, options=LOAN_DETAILS, populate_existing=True)


def _open_loan(db: Session, prestamo_id: int, caller: Socio) -> Prestamo:
    """The loan, once it is this request's turn and nobody has closed it meanwhile."""
    prestamo = db.get(Prestamo, prestamo_id, options=LOAN_DETAILS)
    if prestamo is None or not (caller.es_bibliotecario or prestamo.socio_id == caller.id):
        raise NotFound("prestamo_no_encontrado", f"Préstamo con ID {prestamo_id} no encontrado")
    lock_copy(db, prestamo.ejemplar_id)
    db.refresh(prestamo, ["devuelto_en", "vence_el", "renovaciones"])
    if prestamo.devuelto_en is not None:
        raise DomainError("prestamo_devuelto", f"El préstamo {prestamo_id} ya se devolvió")
    return prestamo


def _require_lendable(db: Session, copy: Ejemplar, socio_id: int) -> None:
    if copy.baja_en is not None:
        raise DomainError("ejemplar_de_baja", f"El ejemplar {copy.id} está dado de baja")
    on_loan = exists().where(Prestamo.ejemplar_id == copy.id, Prestamo.devuelto_en.is_(None))
    if db.scalar(select(on_loan)):
        raise _already_lent(copy.id)
    set_aside = exists().where(
        Reserva.ejemplar_id == copy.id,
        Reserva.estado == EstadoReserva.LISTA,
        Reserva.socio_id != socio_id,
    )
    if db.scalar(select(set_aside)):
        raise DomainError("ejemplar_apartado", f"El ejemplar {copy.id} espera a otro socio")


def _already_lent(ejemplar_id: int) -> DomainError:
    return DomainError("ejemplar_prestado", f"El ejemplar {ejemplar_id} ya está prestado")
