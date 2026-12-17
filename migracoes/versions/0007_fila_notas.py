"""Fila de notas: QR lido fora de casa, consultado na SEFAZ depois, uma por vez.

Revisão: 0007
Anterior: 0006
"""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "fila_notas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chave", sa.String(44), nullable=False, unique=True),
        sa.Column("link", sa.String(1000), nullable=False),
        sa.Column("tentativas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ultima_tentativa", sa.DateTime(), nullable=True),
        sa.Column("importada", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("criada_em", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("fila_notas")
