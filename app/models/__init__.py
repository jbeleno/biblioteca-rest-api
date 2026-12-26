"""Every table, imported together so that ``Base.metadata`` is complete."""
from app.database import Base
from app.models.catalogo import Autor, Libro, Obra

__all__ = ["Autor", "Base", "Libro", "Obra"]
