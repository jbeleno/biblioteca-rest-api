"""Every table, imported together so that ``Base.metadata`` is complete."""
from app.database import Base
from app.models.catalogo import Autor, Ejemplar, Libro, Obra
from app.models.circulacion import EstadoReserva, Multa, Prestamo, Reserva
from app.models.socios import Rol, Sesion, Socio

__all__ = [
    "Autor", "Base", "Ejemplar", "EstadoReserva", "Libro", "Multa", "Obra", "Prestamo", "Reserva",
    "Rol", "Sesion", "Socio",
]
