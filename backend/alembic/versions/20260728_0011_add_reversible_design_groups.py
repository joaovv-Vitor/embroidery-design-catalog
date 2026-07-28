"""add reversible design groups

Revision ID: 20260728_0011
Revises: 20260728_0010
Create Date: 2026-07-28
"""

import sqlalchemy as sa

from alembic import op

revision = "20260728_0011"
down_revision = "20260728_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "desenhos",
        sa.Column(
            "eh_agrupamento",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "desenhos",
        sa.Column("agrupamento_pai_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_desenhos_agrupamento_pai_id",
        "desenhos",
        "desenhos",
        ["agrupamento_pai_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_desenhos_agrupamento_sem_pai",
        "desenhos",
        "NOT eh_agrupamento OR agrupamento_pai_id IS NULL",
    )
    op.create_index(
        "ix_desenhos_agrupamento_pai_id",
        "desenhos",
        ["agrupamento_pai_id"],
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE desenhos "
            "SET agrupamento_pai_id = NULL "
            "WHERE agrupamento_pai_id IS NOT NULL"
        )
    )
    op.execute(
        sa.text(
            "DELETE FROM desenhos "
            "WHERE eh_agrupamento IS TRUE"
        )
    )
    op.drop_index(
        "ix_desenhos_agrupamento_pai_id",
        table_name="desenhos",
    )
    op.drop_constraint(
        "ck_desenhos_agrupamento_sem_pai",
        "desenhos",
        type_="check",
    )
    op.drop_constraint(
        "fk_desenhos_agrupamento_pai_id",
        "desenhos",
        type_="foreignkey",
    )
    op.drop_column("desenhos", "agrupamento_pai_id")
    op.drop_column("desenhos", "eh_agrupamento")
