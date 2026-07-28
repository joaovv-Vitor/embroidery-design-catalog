"""add reliable batch import lifecycle

Revision ID: 20260728_0008
Revises: 20260726_0007
Create Date: 2026-07-28
"""

import sqlalchemy as sa

from alembic import op

revision = "20260728_0008"
down_revision = "20260726_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("importacoes", sa.Column("origem_importacao_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_importacoes_origem_importacao_id",
        "importacoes",
        "origens_importacao",
        ["origem_importacao_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_importacoes_origem_importacao_id",
        "importacoes",
        ["origem_importacao_id"],
    )

    op.execute(
        """
        UPDATE itens_importacao
        SET status = CASE
            WHEN status = 'falha' AND motivo_falha = 'Esta matriz já foi importada anteriormente.'
                THEN 'duplicado'
            WHEN status = 'falha' THEN 'erro'
            ELSE status
        END
        """
    )
    op.execute(
        """
        UPDATE importacoes
        SET status = CASE
            WHEN status = 'concluida' AND arquivos_com_falha > 0 THEN 'concluido_com_erros'
            WHEN status = 'concluida' THEN 'concluido'
            ELSE status
        END
        """
    )

    op.create_check_constraint(
        "ck_importacoes_status",
        "importacoes",
        "status IN ('aguardando', 'processando', 'concluido', 'concluido_com_erros')",
    )
    op.create_check_constraint(
        "ck_itens_importacao_status",
        "itens_importacao",
        "status IN ('aguardando', 'processando', 'importado', 'duplicado', 'invalido', 'erro')",
    )
    op.create_index("ix_importacoes_status", "importacoes", ["status"])
    op.create_index("ix_itens_importacao_status", "itens_importacao", ["status"])


def downgrade() -> None:
    op.drop_index("ix_itens_importacao_status", table_name="itens_importacao")
    op.drop_index("ix_importacoes_status", table_name="importacoes")
    op.drop_constraint("ck_itens_importacao_status", "itens_importacao", type_="check")
    op.drop_constraint("ck_importacoes_status", "importacoes", type_="check")

    op.execute(
        """
        UPDATE itens_importacao
        SET status = CASE
            WHEN status IN ('duplicado', 'invalido', 'erro') THEN 'falha'
            WHEN status IN ('aguardando', 'processando') THEN 'falha'
            ELSE status
        END
        """
    )
    op.execute(
        """
        UPDATE importacoes
        SET status = CASE
            WHEN status IN ('concluido', 'concluido_com_erros') THEN 'concluida'
            WHEN status = 'aguardando' THEN 'processando'
            ELSE status
        END
        """
    )

    op.drop_index("ix_importacoes_origem_importacao_id", table_name="importacoes")
    op.drop_constraint(
        "fk_importacoes_origem_importacao_id",
        "importacoes",
        type_="foreignkey",
    )
    op.drop_column("importacoes", "origem_importacao_id")
