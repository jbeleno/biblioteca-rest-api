"""The queue of a work. Rule: while somebody waits, no copy sits free on the shelf."""
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.catalogo.works import lock_work
from app.config import settings
from app.models import Ejemplar, EstadoReserva, Libro, Reserva
from app.models.availability import AVAILABLE


def take_turn(db: Session, obra_id: int) -> None:
    """First step of every change in circulation: wait for the work and bring it up to date."""
    lock_work(db, obra_id)
    share_out(db, obra_id)


def share_out(db: Session, obra_id: int) -> None:
    """Drop the turns nobody picked up in time and set free copies aside for the next ones."""
    db.flush()
    db.execute(
        update(Reserva)
        .where(
            Reserva.obra_id == obra_id,
            Reserva.estado == EstadoReserva.LISTA,
            Reserva.lista_hasta <= func.now(),
        )
        .values(estado=EstadoReserva.CADUCADA, ejemplar_id=None, lista_hasta=None)
    )
    waiting = db.scalars(
        select(Reserva)
        .where(Reserva.obra_id == obra_id, Reserva.estado == EstadoReserva.EN_COLA)
        .order_by(Reserva.id)
    ).all()
    if not waiting:
        return
    free = db.scalars(
        select(Ejemplar.id)
        .join(Ejemplar.libro)
        .where(Libro.obra_id == obra_id, AVAILABLE)
        .order_by(Ejemplar.id)
        .limit(len(waiting))
    ).all()
    for reserva, ejemplar_id in zip(waiting, free, strict=False):
        reserva.estado = EstadoReserva.LISTA
        reserva.ejemplar_id = ejemplar_id
        reserva.lista_hasta = func.now() + timedelta(days=settings.dias_recogida)
    db.flush()


def close(reserva: Reserva, estado: EstadoReserva) -> None:
    reserva.estado = estado
    reserva.ejemplar_id = None
    reserva.lista_hasta = None


def expire_all(db: Session) -> int:
    """Move every queue with an overdue turn. Returns how many works had one."""
    overdue = db.scalars(
        select(Reserva.obra_id)
        .where(Reserva.estado == EstadoReserva.LISTA, Reserva.lista_hasta <= func.now())
        .distinct()
        .order_by(Reserva.obra_id)
    ).all()
    for obra_id in overdue:
        take_turn(db, obra_id)
    return len(overdue)
