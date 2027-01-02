"""comptes vendeurs

Revision ID: e07b5c92d1f4
Revises: d94a1f63c8b2
Create Date: 2027-01-02 16:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e07b5c92d1f4"
down_revision: str | Sequence[str] | None = "d94a1f63c8b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIG_INT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "seller_account",
        # Vient de la table user : pas de numérotation automatique.
        sa.Column("user_id", BIG_INT, autoincrement=False, nullable=False),
        sa.Column("stripe_account_id", sa.String(length=255), nullable=False),
        sa.Column("charges_enabled", sa.Boolean(), nullable=False),
        sa.Column("payouts_enabled", sa.Boolean(), nullable=False),
        sa.Column("date_creation", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_seller_account_user_id_user")
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_seller_account")),
        sa.UniqueConstraint(
            "stripe_account_id", name=op.f("uq_seller_account_stripe_account_id")
        ),
    )


def downgrade() -> None:
    op.drop_table("seller_account")
