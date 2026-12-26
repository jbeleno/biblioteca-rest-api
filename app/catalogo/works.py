"""Works: found or created by author and title, and removed when nothing refers to them."""
from sqlalchemy import delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.errors import DomainError, InvalidRequest, NotFound, conflicts
from app.models import Autor, Libro, Obra


def lock_work(db: Session, obra_id: int) -> Obra:
    """Whatever changes a work waits here for its turn.

    Always before touching its books: taking them in another order deadlocks.
    """
    obra = db.get(Obra, obra_id, with_for_update=True, populate_existing=True)
    if obra is None:
        raise NotFound("obra_no_encontrada", f"Obra con ID {obra_id} no encontrada")
    return obra


def moved_meanwhile() -> DomainError:
    """For whoever locks the work of a book and finds the book in another one."""
    return DomainError("libro_cambiado", "Alguien acaba de cambiar este libro: reinténtalo")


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
    """Rename the (locked) work if this is its only edition; otherwise move just this edition."""
    work = libro.obra
    target = db.scalar(select(Obra.id).where(Obra.autor_id == autor_id, Obra.titulo == titulo))
    editions = db.scalar(select(func.count()).where(Libro.obra_id == work.id))
    if target is None and editions == 1:
        _require_author(db, autor_id)
        just_created = DomainError("obra_repetida", "Esa obra se acaba de crear: reinténtalo")
        with conflicts(db, uq_obras_autor_titulo=just_created):
            work.titulo, work.autor_id = titulo, autor_id
        return
    destination = work_id(db, autor_id, titulo)
    libro.obra_id = destination
    db.flush()
    forget_empty_work(db, work.id)


def forget_empty_work(db: Session, obra_id: int) -> None:
    has_editions = exists().where(Libro.obra_id == Obra.id)
    db.execute(delete(Obra).where(Obra.id == obra_id, ~has_editions))


def _require_author(db: Session, autor_id: int) -> None:
    if db.get(Autor, autor_id) is None:
        raise InvalidRequest("autor_no_existe", f"Autor con ID {autor_id} no existe")
