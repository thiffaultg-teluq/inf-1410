"""utilisateurs

Revision ID: 3a91c5e07d24
Revises: 8f2d6b41c9e7
Create Date: 2027-01-02 09:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3a91c5e07d24"
down_revision: str | Sequence[str] | None = "8f2d6b41c9e7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user",
        sa.Column(
            "id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("first_name", sa.String(length=96), nullable=False),
        sa.Column("last_name", sa.String(length=96), nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("password", sa.String(length=255), nullable=False),
        sa.Column("password_changed_on", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stripe_customer_id", sa.String(length=255), nullable=True),
        sa.Column("date_creation", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user")),
        sa.UniqueConstraint("email", name=op.f("uq_user_email")),
        sa.UniqueConstraint(
            "stripe_customer_id", name=op.f("uq_user_stripe_customer_id")
        ),
    )


def downgrade() -> None:
    op.drop_table("user")
