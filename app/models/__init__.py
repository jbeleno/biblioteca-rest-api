"""Every table, imported together so that ``Base.metadata`` is complete."""
from app.database import Base
from app.models.catalogo import Autor, Libro, Obra
from app.models.socios import Rol, Sesion, Socio

__all__ = ["Autor", "Base", "Libro", "Obra", "Rol", "Sesion", "Socio"]
