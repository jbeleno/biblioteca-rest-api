"""Which copies can be lent right now."""
from sqlalchemy import exists, func

from app.models.catalogo import Ejemplar, Libro
from app.models.circulacion import EstadoReserva, Prestamo, Reserva

ON_LOAN = exists().where(Prestamo.ejemplar_id == Ejemplar.id, Prestamo.devuelto_en.is_(None))
SET_ASIDE = exists().where(
    Reserva.ejemplar_id == Ejemplar.id,
    Reserva.estado == EstadoReserva.LISTA,
    Reserva.lista_hasta > func.now(),
)
FREE = Ejemplar.baja_en.is_(None) & ~ON_LOAN & ~SET_ASIDE
# Turns nobody picked up in time leave copies free, but they belong to whoever is waiting
AWAITED = exists().where(
    Reserva.obra_id == Libro.obra_id, Reserva.estado == EstadoReserva.EN_COLA
)
