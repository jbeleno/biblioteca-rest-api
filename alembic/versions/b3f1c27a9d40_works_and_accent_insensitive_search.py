"""works separated from editions, dates with time zone and accent insensitive search

Revision ID: b3f1c27a9d40
Revises: 94c64939026d

"""
import sqlalchemy as sa
from alembic import op

revision = "b3f1c27a9d40"
down_revision = "94c64939026d"
branch_labels = None
depends_on = None


def _searchable(column: str) -> sa.Column[str]:
    text = sa.Computed(f"normalizar({column}::text)", persisted=True)
    return sa.Column(f"{column}_buscable", sa.Text(), text, nullable=False)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent SCHEMA public")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm SCHEMA public")
    # unaccent() is only STABLE because its dictionary could change; a generated column needs more
    op.execute(
        """
        CREATE FUNCTION public.normalizar(texto text) RETURNS text
        LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
        AS $$ SELECT lower(public.unaccent('public.unaccent', texto)) $$
        """
    )

    op.create_table(
        "obras",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("titulo", sa.String(300), nullable=False),
        _searchable("titulo"),
        sa.Column("autor_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["autor_id"], ["autores.id"], name="obras_autor_id_fkey", ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("autor_id", "titulo", name="uq_obras_autor_titulo"),
    )
    op.execute(
        "INSERT INTO obras (autor_id, titulo) "
        "SELECT autor_id, titulo FROM libros GROUP BY autor_id, titulo ORDER BY min(id)"
    )
    op.add_column("libros", sa.Column("obra_id", sa.Integer()))
    op.execute(
        "UPDATE libros SET obra_id = obras.id FROM obras "
        "WHERE obras.autor_id = libros.autor_id AND obras.titulo = libros.titulo"
    )
    op.alter_column("libros", "obra_id", nullable=False)
    op.create_foreign_key(
        "libros_obra_id_fkey", "libros", "obras", ["obra_id"], ["id"], ondelete="RESTRICT"
    )
    op.create_index("ix_libros_obra_id", "libros", ["obra_id"])
    op.drop_column("libros", "autor_id")
    op.drop_column("libros", "titulo")

    op.drop_index("ix_libros_id", "libros")
    op.drop_index("ix_autores_id", "autores")
    op.drop_index("ix_autores_nombre", "autores")
    op.add_column("autores", _searchable("nombre"))
    for table, column in (("obras", "titulo_buscable"), ("autores", "nombre_buscable")):
        op.create_index(
            f"ix_{table}_busqueda", table, [column],
            postgresql_using="gin", postgresql_ops={column: "gin_trgm_ops"},
        )

    for table in ("autores", "libros"):
        op.execute(
            f"ALTER TABLE {table} "
            "ALTER created_at TYPE timestamptz USING created_at AT TIME ZONE 'UTC', "
            "ALTER created_at SET DEFAULT now()"
        )


def downgrade() -> None:
    for table in ("autores", "libros"):
        op.execute(
            f"ALTER TABLE {table} ALTER created_at DROP DEFAULT, "
            "ALTER created_at TYPE timestamp USING created_at AT TIME ZONE 'UTC'"
        )
    op.drop_column("autores", "nombre_buscable")
    op.create_index("ix_autores_nombre", "autores", ["nombre"])
    op.create_index("ix_autores_id", "autores", ["id"])
    op.create_index("ix_libros_id", "libros", ["id"])

    op.add_column("libros", sa.Column("titulo", sa.String(300)))
    op.add_column("libros", sa.Column("autor_id", sa.Integer()))
    op.execute(
        "UPDATE libros SET titulo = obras.titulo, autor_id = obras.autor_id "
        "FROM obras WHERE obras.id = libros.obra_id"
    )
    op.alter_column("libros", "titulo", nullable=False)
    op.alter_column("libros", "autor_id", nullable=False)
    op.create_foreign_key(
        "libros_autor_id_fkey", "libros", "autores", ["autor_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index("ix_libros_titulo", "libros", ["titulo"])
    op.create_index("ix_libros_autor_id", "libros", ["autor_id"])
    op.drop_column("libros", "obra_id")
    op.drop_table("obras")
    op.execute("DROP FUNCTION public.normalizar(text)")
