"""marchands

Revision ID: b18c4e6f20d7
Revises: 9e6b3d72a4c1
Create Date: 2027-01-02 13:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b18c4e6f20d7"
down_revision: str | Sequence[str] | None = "9e6b3d72a4c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIG_INT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

MERCHANT_TYPES = ["restaurant", "café", "boulangerie", "crèmerie", "autre"]
STATUSES = ["en attente de paiement", "approuvée", "refusée", "annulée"]


def upgrade() -> None:
    merchant_type = op.create_table(
        "merchant_type",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("name", sa.String(length=56), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_merchant_type")),
    )
    op.bulk_insert(merchant_type, [{"name": name} for name in MERCHANT_TYPES])
    merchant_participation_status = op.create_table(
        "merchant_participation_status",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("name", sa.String(length=56), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_merchant_participation_status")),
    )
    op.bulk_insert(merchant_participation_status, [{"name": name} for name in STATUSES])
    op.create_table(
        "merchant",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("owner_user_id", BIG_INT, nullable=False),
        sa.Column("merchant_type_id", BIG_INT, nullable=False),
        sa.Column("name", sa.String(length=96), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("address", sa.String(length=96), nullable=False),
        sa.Column("postal_code", sa.CHAR(length=6), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("website", sa.String(length=255), nullable=True),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column("date_creation", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["user.id"], name=op.f("fk_merchant_owner_user_id_user")
        ),
        sa.ForeignKeyConstraint(
            ["merchant_type_id"],
            ["merchant_type.id"],
            name=op.f("fk_merchant_merchant_type_id_merchant_type"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_merchant")),
    )
    op.create_index(op.f("ix_merchant_owner_user_id"), "merchant", ["owner_user_id"])
    op.create_table(
        "merchant_participation",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("merchant_id", BIG_INT, nullable=False),
        sa.Column("garage_sale_id", BIG_INT, nullable=False),
        sa.Column("banner_url", sa.String(length=500), nullable=True),
        sa.Column("message", sa.String(length=255), nullable=False),
        sa.Column("merchant_participation_status_id", BIG_INT, nullable=False),
        sa.Column("fee_subtotal", sa.Integer(), nullable=False),
        sa.Column("fee_gst", sa.Integer(), nullable=False),
        sa.Column("fee_qst", sa.Integer(), nullable=False),
        sa.Column("fee_total", sa.Integer(), nullable=False),
        sa.Column("date_creation", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "fee_total = fee_subtotal + fee_gst + fee_qst",
            name=op.f("ck_merchant_participation_fee_total"),
        ),
        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchant.id"],
            name=op.f("fk_merchant_participation_merchant_id_merchant"),
        ),
        sa.ForeignKeyConstraint(
            ["garage_sale_id"],
            ["garage_sale.id"],
            name=op.f("fk_merchant_participation_garage_sale_id_garage_sale"),
        ),
        # Le nom de la convention dépasse les 63 caractères de PostgreSQL.
        sa.ForeignKeyConstraint(
            ["merchant_participation_status_id"],
            ["merchant_participation_status.id"],
            name=op.f("fk_merchant_participation_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_merchant_participation")),
    )
    op.create_index(
        op.f("ix_merchant_participation_merchant_id"),
        "merchant_participation",
        ["merchant_id"],
    )
    op.create_index(
        op.f("ix_merchant_participation_garage_sale_id"),
        "merchant_participation",
        ["garage_sale_id"],
    )


def downgrade() -> None:
    for table in (
        "merchant_participation",
        "merchant",
        "merchant_participation_status",
        "merchant_type",
    ):
        # Supprime aussi les index de la table.
        op.drop_table(table)
