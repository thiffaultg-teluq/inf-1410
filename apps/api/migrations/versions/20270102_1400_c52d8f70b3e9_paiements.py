"""paiements

Revision ID: c52d8f70b3e9
Revises: b18c4e6f20d7
Create Date: 2027-01-02 14:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "c52d8f70b3e9"
down_revision: str | Sequence[str] | None = "b18c4e6f20d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIG_INT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

# L'ordre compte : les index plus bas utilisent les id 2 et 6.
STATUSES = [
    "en attente",
    "réussi",
    "échoué",
    "expiré",
    "remboursé",
    "partiellement remboursé",
]
COLLECTED = sa.text("payment_status_id IN (2, 6)")


def upgrade() -> None:
    payment_status = op.create_table(
        "payment_status",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("name", sa.String(length=56), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment_status")),
    )
    # Un INSERT à la fois, pour que la numérotation suive l'ordre de la liste.
    for name in STATUSES:
        op.execute(payment_status.insert().values(name=name))
    op.create_table(
        "payment",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("user_id", BIG_INT, nullable=False),
        sa.Column("participation_id", BIG_INT, nullable=True),
        sa.Column("merchant_participation_id", BIG_INT, nullable=True),
        sa.Column("payment_status_id", BIG_INT, nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), nullable=False),
        sa.Column("stripe_checkout_session_id", sa.String(length=255), nullable=True),
        sa.Column("stripe_payment_intent_id", sa.String(length=255), nullable=True),
        sa.Column("date_creation", sa.DateTime(timezone=True), nullable=False),
        sa.Column("date_paid", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(participation_id IS NULL) <> (merchant_participation_id IS NULL)",
            name=op.f("ck_payment_single_target"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_payment_user_id_user")
        ),
        sa.ForeignKeyConstraint(
            ["participation_id"],
            ["participation.id"],
            name=op.f("fk_payment_participation_id_participation"),
        ),
        sa.ForeignKeyConstraint(
            ["merchant_participation_id"],
            ["merchant_participation.id"],
            name=op.f("fk_payment_merchant_participation_id_merchant_participation"),
        ),
        sa.ForeignKeyConstraint(
            ["payment_status_id"],
            ["payment_status.id"],
            name=op.f("fk_payment_payment_status_id_payment_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment")),
        sa.UniqueConstraint(
            "stripe_checkout_session_id",
            name=op.f("uq_payment_stripe_checkout_session_id"),
        ),
        sa.UniqueConstraint(
            "stripe_payment_intent_id", name=op.f("uq_payment_stripe_payment_intent_id")
        ),
    )
    op.create_index(op.f("ix_payment_user_id"), "payment", ["user_id"])
    for column in ("participation_id", "merchant_participation_id"):
        op.create_index(op.f(f"ix_payment_{column}"), "payment", [column])
        op.create_index(
            f"uq_payment_{column}_collected",
            "payment",
            [column],
            unique=True,
            postgresql_where=COLLECTED,
            sqlite_where=COLLECTED,
        )
    op.create_table(
        "refund",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("payment_id", BIG_INT, nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False),
        sa.Column("stripe_refund_id", sa.String(length=255), nullable=False),
        sa.Column("requested_by_user_id", BIG_INT, nullable=False),
        sa.Column("date_creation", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["payment_id"], ["payment.id"], name=op.f("fk_refund_payment_id_payment")
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["user.id"],
            name=op.f("fk_refund_requested_by_user_id_user"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refund")),
        sa.UniqueConstraint(
            "stripe_refund_id", name=op.f("uq_refund_stripe_refund_id")
        ),
    )
    op.create_index(op.f("ix_refund_payment_id"), "refund", ["payment_id"])
    op.create_table(
        "stripe_event",
        sa.Column("id", sa.String(length=255), nullable=False),
        sa.Column("type", sa.String(length=100), nullable=False),
        sa.Column(
            "payload", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False
        ),
        sa.Column("date_received", sa.DateTime(timezone=True), nullable=False),
        sa.Column("date_processed", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stripe_event")),
    )


def downgrade() -> None:
    for table in ("stripe_event", "refund", "payment", "payment_status"):
        # Supprime aussi les index de la table.
        op.drop_table(table)
