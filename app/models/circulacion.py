"""Circulation: loans, reservations and fines."""
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, query_expression, relationship

from app.database import Base
from app.models.catalogo import Ejemplar, Obra


class Prestamo(Base):
    __tablename__ = "prestamos"
    __table_args__ = (
        CheckConstraint("devuelto_en >= prestado_en", name="ck_prestamos_devolucion"),
        CheckConstraint("renovaciones >= 0", name="ck_prestamos_renovaciones"),
        Index(
            "uq_prestamos_abierto", "ejemplar_id",
            unique=True, postgresql_where=text("devuelto_en IS NULL"),
        ),
        Index("ix_prestamos_socio_id", "socio_id", "id"),
        Index(
            "ix_prestamos_vencimiento", "vence_el", "id",
            postgresql_where=text("devuelto_en IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ejemplar_id: Mapped[int] = mapped_column(ForeignKey("ejemplares.id", ondelete="RESTRICT"))
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id", ondelete="RESTRICT"))
    prestado_en: Mapped[datetime] = mapped_column(server_default=func.now())
    vence_el: Mapped[date]
    devuelto_en: Mapped[datetime | None]
    renovaciones: Mapped[int] = mapped_column(default=0, server_default="0")

    ejemplar: Mapped[Ejemplar] = relationship()
    multa: Mapped["Multa | None"] = relationship(back_populates="prestamo")


class Multa(Base):
    __tablename__ = "multas"
    __table_args__ = (
        CheckConstraint("monto > 0", name="ck_multas_monto"),
        Index("ix_multas_pendientes", "id", postgresql_where=text("pagada_en IS NULL")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    prestamo_id: Mapped[int] = mapped_column(
        ForeignKey("prestamos.id", ondelete="RESTRICT"), unique=True
    )
    monto: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    creada_en: Mapped[datetime] = mapped_column(server_default=func.now())
    pagada_en: Mapped[datetime | None]

    prestamo: Mapped[Prestamo] = relationship(back_populates="multa")


class EstadoReserva(StrEnum):
    EN_COLA = "en_cola"
    LISTA = "lista"
    CUMPLIDA = "cumplida"
    CANCELADA = "cancelada"
    CADUCADA = "caducada"


LIVE = text("estado IN ('en_cola', 'lista')")
READY = text("estado = 'lista'")


class Reserva(Base):
    """A turn for any copy of a work. While ``lista`` it holds one copy until ``lista_hasta``."""

    __tablename__ = "reservas"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('en_cola', 'lista', 'cumplida', 'cancelada', 'caducada')",
            name="ck_reservas_estado",
        ),
        CheckConstraint(
            "num_nonnulls(ejemplar_id, lista_hasta) = CASE estado WHEN 'lista' THEN 2 ELSE 0 END",
            name="ck_reservas_apartado",
        ),
        Index("uq_reservas_viva", "socio_id", "obra_id", unique=True, postgresql_where=LIVE),
        Index("uq_reservas_ejemplar", "ejemplar_id", unique=True, postgresql_where=READY),
        Index("ix_reservas_obra_id", "obra_id", "id"),
        Index("ix_reservas_socio_id", "socio_id", "id"),
        Index("ix_reservas_caducidad", "lista_hasta", postgresql_where=READY),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    obra_id: Mapped[int] = mapped_column(ForeignKey("obras.id", ondelete="RESTRICT"))
    socio_id: Mapped[int] = mapped_column(ForeignKey("socios.id", ondelete="RESTRICT"))
    estado: Mapped[str] = mapped_column(String(10), default=EstadoReserva.EN_COLA)
    ejemplar_id: Mapped[int | None] = mapped_column(
        ForeignKey("ejemplares.id", ondelete="RESTRICT")
    )
    lista_hasta: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    obra: Mapped[Obra] = relationship()

    # Filled in by the queries that ask for it
    posicion: Mapped[int | None] = query_expression()
