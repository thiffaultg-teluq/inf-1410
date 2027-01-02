"""commandes

Revision ID: f6a83d15b7c0
Revises: e07b5c92d1f4
Create Date: 2027-01-02 17:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.schema import conv

revision: str = "f6a83d15b7c0"
down_revision: str | Sequence[str] | None = "e07b5c92d1f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIG_INT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

ORDER_STATUSES = ["en attente", "payée", "expirée", "annulée", "remboursée"]
SELLER_ORDER_STATUSES = [
    "à préparer",
    "prête à récupérer",
    "récupérée",
    "annulée",
    "remboursée",
]

# Un paiement règle une seule chose : deux possibilités avant, trois maintenant.
# conv et non op.f, qui ne fonctionne pas hors d'une migration en cours.
SINGLE_TARGET = conv("ck_payment_single_target")
OLD_TARGET = sa.CheckConstraint(
    "(participation_id IS NULL) <> (merchant_participation_id IS NULL)",
    name=SINGLE_TARGET,
)
NEW_TARGET = sa.CheckConstraint(
    "CASE WHEN participation_id IS NULL THEN 0 ELSE 1 END"
    " + CASE WHEN merchant_participation_id IS NULL THEN 0 ELSE 1 END"
    " + CASE WHEN order_id IS NULL THEN 0 ELSE 1 END = 1",
    name=SINGLE_TARGET,
)
COLLECTED = sa.text("payment_status_id IN (2, 6)")


def _create_reference_table(name: str, values: list[str]) -> None:
    table = op.create_table(
        name,
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("name", sa.String(length=56), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{name}")),
    )
    op.bulk_insert(table, [{"name": value} for value in values])


def upgrade() -> None:
    _create_reference_table("order_status", ORDER_STATUSES)
    _create_reference_table("seller_order_status", SELLER_ORDER_STATUSES)
    op.create_table(
        "order",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("buyer_user_id", BIG_INT, nullable=True),
        sa.Column("order_status_id", BIG_INT, nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("subtotal", sa.Integer(), nullable=False),
        sa.Column("service_fee", sa.Integer(), nullable=False),
        sa.Column("gst", sa.Integer(), nullable=False),
        sa.Column("qst", sa.Integer(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), nullable=False),
        sa.Column("date_creation", sa.DateTime(timezone=True), nullable=False),
        sa.Column("date_paid", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "total = subtotal + service_fee + gst + qst", name=op.f("ck_order_total")
        ),
        sa.ForeignKeyConstraint(
            ["buyer_user_id"], ["user.id"], name=op.f("fk_order_buyer_user_id_user")
        ),
        sa.ForeignKeyConstraint(
            ["order_status_id"],
            ["order_status.id"],
            name=op.f("fk_order_order_status_id_order_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_order")),
    )
    op.create_index(op.f("ix_order_buyer_user_id"), "order", ["buyer_user_id"])
    op.create_table(
        "seller_order",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("order_id", BIG_INT, nullable=False),
        sa.Column("seller_user_id", BIG_INT, nullable=False),
        sa.Column("pickup_participation_id", BIG_INT, nullable=False),
        sa.Column("seller_order_status_id", BIG_INT, nullable=False),
        sa.Column("subtotal", sa.Integer(), nullable=False),
        sa.Column("application_fee", sa.Integer(), nullable=False),
        sa.Column("payout_amount", sa.Integer(), nullable=False),
        sa.Column("stripe_transfer_id", sa.String(length=255), nullable=True),
        sa.Column("date_picked_up", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "payout_amount = subtotal - application_fee",
            name=op.f("ck_seller_order_payout_amount"),
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["order.id"], name=op.f("fk_seller_order_order_id_order")
        ),
        sa.ForeignKeyConstraint(
            ["seller_user_id"],
            ["user.id"],
            name=op.f("fk_seller_order_seller_user_id_user"),
        ),
        sa.ForeignKeyConstraint(
            ["pickup_participation_id"],
            ["participation.id"],
            name=op.f("fk_seller_order_pickup_participation_id_participation"),
        ),
        sa.ForeignKeyConstraint(
            ["seller_order_status_id"],
            ["seller_order_status.id"],
            name=op.f("fk_seller_order_seller_order_status_id_seller_order_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_seller_order")),
        sa.UniqueConstraint(
            "stripe_transfer_id", name=op.f("uq_seller_order_stripe_transfer_id")
        ),
    )
    for column in ("order_id", "seller_user_id", "pickup_participation_id"):
        op.create_index(op.f(f"ix_seller_order_{column}"), "seller_order", [column])
    op.create_table(
        "order_item",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("seller_order_id", BIG_INT, nullable=False),
        sa.Column("item_id", BIG_INT, nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("unit_price", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["seller_order_id"],
            ["seller_order.id"],
            name=op.f("fk_order_item_seller_order_id_seller_order"),
        ),
        sa.ForeignKeyConstraint(
            ["item_id"], ["item.id"], name=op.f("fk_order_item_item_id_item")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_order_item")),
    )
    op.create_index(
        op.f("ix_order_item_seller_order_id"), "order_item", ["seller_order_id"]
    )
    op.create_index(op.f("ix_order_item_item_id"), "order_item", ["item_id"])
    op.create_index(
        "uq_order_item_item_id_active",
        "order_item",
        ["item_id"],
        unique=True,
        postgresql_where=sa.text("is_active"),
        sqlite_where=sa.text("is_active"),
    )

    # batch : SQLite (tests) ne peut pas modifier les contraintes d'une table existante.
    # Deux étapes : en une seule, SQLite garderait les deux contraintes du même nom.
    with op.batch_alter_table("payment", table_args=(OLD_TARGET,)) as batch_op:
        batch_op.drop_constraint(SINGLE_TARGET, type_="check")
    with op.batch_alter_table("payment") as batch_op:
        batch_op.add_column(sa.Column("order_id", BIG_INT, nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_payment_order_id_order"), "order", ["order_id"], ["id"]
        )
        batch_op.create_check_constraint(SINGLE_TARGET, NEW_TARGET.sqltext)
    op.create_index(op.f("ix_payment_order_id"), "payment", ["order_id"])
    op.create_index(
        "uq_payment_order_id_collected",
        "payment",
        ["order_id"],
        unique=True,
        postgresql_where=COLLECTED,
        sqlite_where=COLLECTED,
    )
    with op.batch_alter_table("refund") as batch_op:
        batch_op.add_column(sa.Column("seller_order_id", BIG_INT, nullable=True))
        batch_op.add_column(
            sa.Column("stripe_transfer_reversal_id", sa.String(255), nullable=True)
        )
        batch_op.create_foreign_key(
            op.f("fk_refund_seller_order_id_seller_order"),
            "seller_order",
            ["seller_order_id"],
            ["id"],
        )
        batch_op.create_unique_constraint(
            op.f("uq_refund_stripe_transfer_reversal_id"),
            ["stripe_transfer_reversal_id"],
        )
    op.create_index(op.f("ix_refund_seller_order_id"), "refund", ["seller_order_id"])


def downgrade() -> None:
    # Échoue s'il existe des paiements de commandes : l'ancien schéma ne peut pas les
    # représenter, et les supprimer effacerait de vraies transactions.
    op.drop_index(op.f("ix_refund_seller_order_id"), table_name="refund")
    with op.batch_alter_table("refund") as batch_op:
        batch_op.drop_constraint(
            op.f("uq_refund_stripe_transfer_reversal_id"), type_="unique"
        )
        batch_op.drop_constraint(
            op.f("fk_refund_seller_order_id_seller_order"), type_="foreignkey"
        )
        batch_op.drop_column("stripe_transfer_reversal_id")
        batch_op.drop_column("seller_order_id")
    op.drop_index("uq_payment_order_id_collected", table_name="payment")
    op.drop_index(op.f("ix_payment_order_id"), table_name="payment")
    with op.batch_alter_table("payment", table_args=(NEW_TARGET,)) as batch_op:
        batch_op.drop_constraint(SINGLE_TARGET, type_="check")
    with op.batch_alter_table("payment") as batch_op:
        batch_op.create_check_constraint(SINGLE_TARGET, OLD_TARGET.sqltext)
        batch_op.drop_constraint(op.f("fk_payment_order_id_order"), type_="foreignkey")
        batch_op.drop_column("order_id")
    for table in (
        "order_item",
        "seller_order",
        "order",
        "seller_order_status",
        "order_status",
    ):
        # Supprime aussi les index de la table.
        op.drop_table(table)
