"""What a member may see and do."""
from datetime import date, datetime

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.errors import DomainError, Forbidden, NotFound
from app.models import Multa, Prestamo, Socio


def today() -> date:
    """The library's date, which is the one that decides whether a loan is late."""
    return datetime.now(settings.zona_horaria).date()


def whose(caller: Socio, socio_id: int | None) -> int | None:
    """Whose records to show: a librarian chooses (none means all); a member sees their own."""
    if caller.es_bibliotecario:
        return socio_id
    if socio_id not in (None, caller.id):
        raise Forbidden("sin_permiso", "Solo un bibliotecario puede hacer esto por otra persona")
    return caller.id


def lock_member(db: Session, socio_id: int) -> Socio:
    """Requests of one member go one at a time, so that their limits cannot be outrun."""
    socio = db.get(Socio, socio_id, with_for_update={"key_share": True}, populate_existing=True)
    if socio is None:
        raise NotFound("socio_no_encontrado", f"Socio con ID {socio_id} no encontrado")
    return socio


def require_good_standing(db: Session, socio_id: int) -> None:
    """Loans before fines: a late loan that comes back in between has already left its fine."""
    late = exists().where(
        Prestamo.socio_id == socio_id, Prestamo.devuelto_en.is_(None), Prestamo.vence_el < today()
    )
    if db.scalar(select(late)):
        raise DomainError("prestamos_vencidos", f"El socio {socio_id} tiene préstamos vencidos")
    unpaid = exists().where(
        Multa.prestamo_id == Prestamo.id, Prestamo.socio_id == socio_id, Multa.pagada_en.is_(None)
    )
    if db.scalar(select(unpaid)):
        raise DomainError("multas_pendientes", f"El socio {socio_id} tiene multas sin pagar")


def count_open_loans(db: Session, socio_id: int) -> int:
    open_loans = select(func.count()).where(
        Prestamo.socio_id == socio_id, Prestamo.devuelto_en.is_(None)
    )
    return db.scalars(open_loans).one()
