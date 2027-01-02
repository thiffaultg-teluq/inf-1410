"""participations

Revision ID: 7d4f9a1c6e35
Revises: 5c7e2b94f1a8
Create Date: 2027-01-02 11:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7d4f9a1c6e35"
down_revision: str | Sequence[str] | None = "5c7e2b94f1a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIG_INT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    participation_status = op.create_table(
        "participation_status",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("name", sa.String(length=56), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_participation_status")),
    )
    op.bulk_insert(
        participation_status,
        [
            {"name": "en attente de paiement"},
            {"name": "approuvée"},
            {"name": "refusée"},
            {"name": "annulée"},
        ],
    )
    op.create_table(
        "participation",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("user_id", BIG_INT, nullable=False),
        sa.Column("garage_sale_id", BIG_INT, nullable=False),
        sa.Column("address", sa.String(length=96), nullable=False),
        sa.Column("postal_code", sa.CHAR(length=6), nullable=False),
        sa.Column("hour_opening", sa.Time(), nullable=False),
        sa.Column("hour_closing", sa.Time(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("participation_status_id", BIG_INT, nullable=False),
        sa.Column("fee_subtotal", sa.Integer(), nullable=False),
        sa.Column("fee_gst", sa.Integer(), nullable=False),
        sa.Column("fee_qst", sa.Integer(), nullable=False),
        sa.Column("fee_total", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "fee_total = fee_subtotal + fee_gst + fee_qst",
            name=op.f("ck_participation_fee_total"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_participation_user_id_user")
        ),
        sa.ForeignKeyConstraint(
            ["garage_sale_id"],
            ["garage_sale.id"],
            name=op.f("fk_participation_garage_sale_id_garage_sale"),
        ),
        sa.ForeignKeyConstraint(
            ["participation_status_id"],
            ["participation_status.id"],
            name=op.f("fk_participation_participation_status_id_participation_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_participation")),
    )
    op.create_index(op.f("ix_participation_user_id"), "participation", ["user_id"])
    op.create_index(
        op.f("ix_participation_garage_sale_id"), "participation", ["garage_sale_id"]
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_participation_garage_sale_id"), table_name="participation")
    op.drop_index(op.f("ix_participation_user_id"), table_name="participation")
    op.drop_table("participation")
    op.drop_table("participation_status")
