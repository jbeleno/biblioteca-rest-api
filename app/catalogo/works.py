"""Works: found or created by author and title, and removed when nothing refers to them."""
from sqlalchemy import delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.errors import DomainError, InvalidRequest, NotFound, conflicts
from app.models import Autor, Libro, Obra, Reserva
from app.models.circulacion import LIVE


def lock_work(db: Session, obra_id: int) -> Obra:
    """Whatever changes a work, or who has or awaits a copy of it, waits here for its turn.

    Always before touching its books and copies: taking them in another order deadlocks.
    """
    obra = db.get(Obra, obra_id, with_for_update=True, populate_existing=True)
    if obra is None:
        raise NotFound("obra_no_encontrada", f"Obra con ID {obra_id} no encontrada")
    return obra


def lock_works(db: Session, *ids: int | None) -> None:
    """Lowest id first: two books that swap works would otherwise wait for each other."""
    works = select(Obra).where(Obra.id.in_(ids)).order_by(Obra.id).with_for_update()
    db.scalars(works.execution_options(populate_existing=True)).all()


def moved_meanwhile() -> DomainError:
    """For whoever locks the work of a book and finds the book in another one."""
    return DomainError("libro_cambiado", "Alguien acaba de cambiar este libro: reinténtalo")


def find_work(db: Session, autor_id: int, titulo: str) -> int | None:
    return db.scalar(select(Obra.id).where(Obra.autor_id == autor_id, Obra.titulo == titulo))


def work_id(db: Session, autor_id: int, titulo: str) -> int:
    """The author's work with that title, created if it is not there yet."""
    _require_author(db, autor_id)
    work = insert(Obra).values(autor_id=autor_id, titulo=titulo)
    # Updating the row, even to the same value, locks it: nobody deletes it before we use it
    found = work.on_conflict_do_update(
        constraint="uq_obras_autor_titulo", set_={"titulo": work.excluded.titulo}
    )
    return db.scalars(found.returning(Obra.id)).one()


def change_work(db: Session, libro: Libro, autor_id: int, titulo: str) -> None:
    """Rename the work if this is its only edition; otherwise move just this edition.

    Both works, if the other one exists, come locked.
    """
    work = libro.obra
    editions = db.scalar(select(func.count()).where(Libro.obra_id == work.id))
    if editions == 1 and find_work(db, autor_id, titulo) is None:
        _require_author(db, autor_id)
        just_created = DomainError("obra_repetida", "Esa obra se acaba de crear: reinténtalo")
        with conflicts(db, uq_obras_autor_titulo=just_created):
            work.titulo, work.autor_id = titulo, autor_id
        return
    destination = work_id(db, autor_id, titulo)
    if db.scalar(select(exists().where(Reserva.obra_id.in_([work.id, destination]), LIVE))):
        raise DomainError("obra_con_reservas", "Hay reservas pendientes de la obra que cambiaría")
    libro.obra_id = destination
    db.flush()
    forget_empty_work(db, work.id)


def forget_empty_work(db: Session, obra_id: int) -> None:
    has_editions = exists().where(Libro.obra_id == Obra.id)
    has_history = exists().where(Reserva.obra_id == Obra.id)
    db.execute(delete(Obra).where(Obra.id == obra_id, ~has_editions, ~has_history))


def _require_author(db: Session, autor_id: int) -> None:
    if db.get(Autor, autor_id) is None:
        raise InvalidRequest("autor_no_existe", f"Autor con ID {autor_id} no existe")
