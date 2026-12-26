"""members and their sessions

Revision ID: c81d5e0f2b77
Revises: b3f1c27a9d40

"""

import sqlalchemy as sa
from alembic import op

revision = "c81d5e0f2b77"
down_revision = "b3f1c27a9d40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "socios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(200), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("rol", sa.String(20), server_default="socio", nullable=False),
        sa.Column("clave_hash", sa.String(200), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("rol IN ('socio', 'bibliotecario')", name="ck_socios_rol"),
        sa.CheckConstraint("email = lower(email)", name="ck_socios_email_minusculas"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_table(
        "sesiones",
        sa.Column("token_hash", sa.LargeBinary(32), nullable=False),
        sa.Column("socio_id", sa.Integer(), nullable=False),
        sa.Column("vence_en", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["socio_id"], ["socios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("token_hash"),
    )
    op.create_index("ix_sesiones_vence_en", "sesiones", ["vence_en"])


def downgrade() -> None:
    op.drop_table("sesiones")
    op.drop_table("socios")
