"""Fines: born when a late loan comes back, closed when they are paid."""
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.circulacion.members import whose
from app.errors import DomainError, NotFound
from app.models import Multa, Prestamo, Socio

FINE_DETAILS = (joinedload(Multa.prestamo),)


def list_fines(
    caller: Socio, socio_id: int | None, pendientes: bool
) -> Select[Multa]:
    found = select(Multa).order_by(Multa.id)
    owner = whose(caller, socio_id)
    if owner is not None:
        found = found.join(Multa.prestamo).where(Prestamo.socio_id == owner)
    return found.where(Multa.pagada_en.is_(None)) if pendientes else found


def pay_fine(db: Session, multa_id: int) -> Multa:
    multa = db.get(Multa, multa_id, with_for_update=True)
    if multa is None:
        raise NotFound("multa_no_encontrada", f"Multa con ID {multa_id} no encontrada")
    if multa.pagada_en is not None:
        raise DomainError("multa_pagada", f"La multa {multa_id} ya estaba pagada")
    multa.pagada_en = func.now()
    db.flush()
    return multa
