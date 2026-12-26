"""The physical copies of an edition."""
from sqlalchemy import Select, exists, func, select
from sqlalchemy.orm import Session, joinedload

from app.catalogo.service import get_libro, lock_libro
from app.catalogo.works import moved_meanwhile
from app.circulacion.queue import share_out, take_turn
from app.circulacion.schemas import EjemplarCreate
from app.errors import DomainError, NotFound, conflicts
from app.models import Ejemplar, EstadoReserva, Prestamo, Reserva


def lock_copy(db: Session, ejemplar_id: int) -> Ejemplar:
    """The copy as it is once it is our turn with its work."""
    obra_id = _get_copy(db, ejemplar_id).libro.obra_id
    take_turn(db, obra_id)
    copy = _get_copy(db, ejemplar_id)
    if copy.libro.obra_id != obra_id:
        raise moved_meanwhile()
    return copy


def list_copies(db: Session, libro_id: int) -> Select[Ejemplar]:
    get_libro(db, libro_id)
    return select(Ejemplar).where(Ejemplar.libro_id == libro_id).order_by(Ejemplar.id)


def add_copy(db: Session, libro_id: int, data: EjemplarCreate) -> Ejemplar:
    libro = lock_libro(db, libro_id)
    take_turn(db, libro.obra_id)
    copy = Ejemplar(libro_id=libro_id, codigo=data.codigo)
    repeated = DomainError("codigo_repetido", f"Ya hay un ejemplar con el código {data.codigo}")
    with conflicts(db, ejemplares_codigo_key=repeated):
        db.add(copy)
    share_out(db, libro.obra_id)
    return copy


def retire_copy(db: Session, ejemplar_id: int) -> None:
    """It stays in the database, with its loans; it just stops being lent."""
    copy = lock_copy(db, ejemplar_id)
    on_loan = exists().where(Prestamo.ejemplar_id == ejemplar_id, Prestamo.devuelto_en.is_(None))
    if db.scalar(select(on_loan)):
        raise DomainError("ejemplar_prestado", f"El ejemplar {ejemplar_id} no ha vuelto todavía")
    copy.baja_en = copy.baja_en or func.now()
    promised = db.scalar(
        select(Reserva).where(
            Reserva.ejemplar_id == ejemplar_id, Reserva.estado == EstadoReserva.LISTA
        )
    )
    if promised is not None:
        promised.estado = EstadoReserva.EN_COLA
        promised.ejemplar_id = promised.lista_hasta = None
    share_out(db, copy.libro.obra_id)


def _get_copy(db: Session, ejemplar_id: int) -> Ejemplar:
    with_book = [joinedload(Ejemplar.libro)]
    copy = db.get(Ejemplar, ejemplar_id, options=with_book, populate_existing=True)
    if copy is None:
        raise NotFound("ejemplar_no_encontrado", f"Ejemplar con ID {ejemplar_id} no encontrado")
    return copy
