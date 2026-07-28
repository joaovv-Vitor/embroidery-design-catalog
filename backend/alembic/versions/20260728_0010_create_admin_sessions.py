"""create persistent admin sessions

Revision ID: 20260728_0010
Revises: 20260728_0009
Create Date: 2026-07-28
"""

import sqlalchemy as sa

from alembic import op

revision = "20260728_0010"
down_revision = "20260728_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sessoes_admin",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "persistente",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("dispositivo", sa.String(length=255), nullable=True),
        sa.Column(
            "criado_em",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ultimo_uso_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revogado_em", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "char_length(token_hash) = 64",
            name="ck_sessoes_admin_token_hash_sha256",
        ),
        sa.CheckConstraint(
            "expira_em > criado_em",
            name="ck_sessoes_admin_expiracao",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_sessoes_admin_token_hash",
        "sessoes_admin",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_sessoes_admin_expira_em",
        "sessoes_admin",
        ["expira_em"],
    )
    op.create_index(
        "ix_sessoes_admin_revogado_em_expira_em",
        "sessoes_admin",
        ["revogado_em", "expira_em"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_sessoes_admin_revogado_em_expira_em",
        table_name="sessoes_admin",
    )
    op.drop_index(
        "ix_sessoes_admin_expira_em",
        table_name="sessoes_admin",
    )
    op.drop_index(
        "ix_sessoes_admin_token_hash",
        table_name="sessoes_admin",
    )
    op.drop_table("sessoes_admin")
