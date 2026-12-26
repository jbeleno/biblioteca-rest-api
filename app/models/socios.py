"""People: members, librarians and their open sessions."""
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, LargeBinary, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Rol(StrEnum):
    SOCIO = "socio"
    BIBLIOTECARIO = "bibliotecario"


class Socio(Base):
    __tablename__ = "socios"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="ck_socios_email_minusculas"),
        CheckConstraint("rol IN ('socio', 'bibliotecario')", name="ck_socios_rol"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    rol: Mapped[str] = mapped_column(String(20), default=Rol.SOCIO, server_default=Rol.SOCIO)
    clave_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    @property
    def es_bibliotecario(self) -> bool:
        return self.rol == Rol.BIBLIOTECARIO


class Sesion(Base):
    """An access token, stored only as its SHA-256."""

    __tablename__ = "sesiones"

    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id", ondelete="CASCADE"))
    vence_en: Mapped[datetime] = mapped_column(index=True)

    socio: Mapped[Socio] = relationship()
