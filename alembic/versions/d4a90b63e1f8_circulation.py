"""copies, loans, reservations and fines

Revision ID: d4a90b63e1f8
Revises: c81d5e0f2b77

"""

import sqlalchemy as sa
from alembic import op

revision = "d4a90b63e1f8"
down_revision = "c81d5e0f2b77"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ejemplares",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("libro_id", sa.Integer(), nullable=False),
        sa.Column("codigo", sa.String(40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("baja_en", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["libro_id"], ["libros.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("codigo"),
    )
    op.create_index("ix_ejemplares_libro_id", "ejemplares", ["libro_id"])
    op.create_table(
        "prestamos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ejemplar_id", sa.Integer(), nullable=False),
        sa.Column("socio_id", sa.Integer(), nullable=False),
        sa.Column(
            "prestado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("vence_el", sa.Date(), nullable=False),
        sa.Column("devuelto_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("renovaciones", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint("devuelto_en >= prestado_en", name="ck_prestamos_devolucion"),
        sa.CheckConstraint("renovaciones >= 0", name="ck_prestamos_renovaciones"),
        sa.ForeignKeyConstraint(["ejemplar_id"], ["ejemplares.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["socio_id"], ["socios.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_prestamos_socio_id", "prestamos", ["socio_id", "id"])
    op.create_index(
        "ix_prestamos_vencimiento",
        "prestamos",
        ["vence_el", "id"],
        postgresql_where=sa.text("devuelto_en IS NULL"),
    )
    op.create_index(
        "uq_prestamos_abierto",
        "prestamos",
        ["ejemplar_id"],
        unique=True,
        postgresql_where=sa.text("devuelto_en IS NULL"),
    )
    op.create_table(
        "reservas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("obra_id", sa.Integer(), nullable=False),
        sa.Column("socio_id", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(10), nullable=False),
        sa.Column("ejemplar_id", sa.Integer(), nullable=True),
        sa.Column("lista_hasta", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "estado IN ('en_cola', 'lista', 'cumplida', 'cancelada', 'caducada')",
            name="ck_reservas_estado",
        ),
        sa.CheckConstraint(
            "num_nonnulls(ejemplar_id, lista_hasta) = CASE estado WHEN 'lista' THEN 2 ELSE 0 END",
            name="ck_reservas_apartado",
        ),
        sa.ForeignKeyConstraint(["ejemplar_id"], ["ejemplares.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["obra_id"], ["obras.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["socio_id"], ["socios.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_reservas_caducidad",
        "reservas",
        ["lista_hasta"],
        postgresql_where=sa.text("estado = 'lista'"),
    )
    op.create_index("ix_reservas_obra_id", "reservas", ["obra_id", "id"])
    op.create_index("ix_reservas_socio_id", "reservas", ["socio_id", "id"])
    op.create_index(
        "uq_reservas_ejemplar",
        "reservas",
        ["ejemplar_id"],
        unique=True,
        postgresql_where=sa.text("estado = 'lista'"),
    )
    op.create_index(
        "uq_reservas_viva",
        "reservas",
        ["socio_id", "obra_id"],
        unique=True,
        postgresql_where=sa.text("estado IN ('en_cola', 'lista')"),
    )
    op.create_table(
        "multas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("prestamo_id", sa.Integer(), nullable=False),
        sa.Column("monto", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "creada_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("pagada_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("monto > 0", name="ck_multas_monto"),
        sa.ForeignKeyConstraint(["prestamo_id"], ["prestamos.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("prestamo_id"),
    )
    op.create_index(
        "ix_multas_pendientes",
        "multas",
        ["id"],
        postgresql_where=sa.text("pagada_en IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("multas")
    op.drop_table("reservas")
    op.drop_table("prestamos")
    op.drop_table("ejemplares")
