"""remove tags and drawing associations

Revision ID: 20260728_0009
Revises: 20260728_0008
Create Date: 2026-07-28
"""

import sqlalchemy as sa

from alembic import op

revision = "20260728_0009"
down_revision = "20260728_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index(
        "ix_desenhos_tags_tag_id_desenho_id",
        table_name="desenhos_tags",
    )
    op.drop_table("desenhos_tags")
    op.drop_table("tags")


def downgrade() -> None:
    """Restore the tag schema without data removed by the upgrade."""
    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("nome_normalizado", sa.String(length=255), nullable=False),
        sa.Column(
            "criado_em",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "nome_normalizado",
            name="uq_tags_nome_normalizado",
        ),
    )
    op.create_table(
        "desenhos_tags",
        sa.Column("desenho_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["desenho_id"],
            ["desenhos.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"],
            ["tags.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("desenho_id", "tag_id"),
    )
    op.create_index(
        "ix_desenhos_tags_tag_id_desenho_id",
        "desenhos_tags",
        ["tag_id", "desenho_id"],
    )
