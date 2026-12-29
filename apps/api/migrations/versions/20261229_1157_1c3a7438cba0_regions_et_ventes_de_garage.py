"""regions et ventes de garage

Revision ID: 1c3a7438cba0
Revises:
Create Date: 2026-12-29 11:57:03.592311

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "1c3a7438cba0"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    garage_sale_status = op.create_table(
        "garage_sale_status",
        sa.Column(
            "id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("name", sa.String(length=56), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_garage_sale_status")),
    )
    # Sans id : PostgreSQL les numérote, ce qui garde sa séquence à jour.
    op.bulk_insert(
        garage_sale_status,
        [
            {"name": "brouillon"},
            {"name": "ouvert aux inscriptions"},
            {"name": "en cours"},
            {"name": "terminé"},
            {"name": "annulé"},
        ],
    )
    op.create_table(
        "region",
        sa.Column(
            "id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column("name", sa.String(length=96), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_region")),
    )
    op.create_table(
        "garage_sale",
        sa.Column(
            "id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=False
        ),
        sa.Column(
            "region_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=96), nullable=False),
        sa.Column(
            "garage_sale_status_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.Column("registration_fee", sa.Integer(), nullable=False),
        sa.Column("merchant_registration_fee", sa.Integer(), nullable=False),
        sa.Column("date_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("date_end", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["garage_sale_status_id"],
            ["garage_sale_status.id"],
            name=op.f("fk_garage_sale_garage_sale_status_id_garage_sale_status"),
        ),
        sa.ForeignKeyConstraint(
            ["region_id"], ["region.id"], name=op.f("fk_garage_sale_region_id_region")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_garage_sale")),
    )
    op.create_index(
        op.f("ix_garage_sale_garage_sale_status_id"),
        "garage_sale",
        ["garage_sale_status_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_garage_sale_region_id"), "garage_sale", ["region_id"], unique=False
    )
    op.create_table(
        "region_postal_code_prefix",
        sa.Column("prefix", sa.CHAR(length=3), nullable=False),
        sa.Column(
            "region_id",
            sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["region_id"],
            ["region.id"],
            name=op.f("fk_region_postal_code_prefix_region_id_region"),
        ),
        sa.PrimaryKeyConstraint("prefix", name=op.f("pk_region_postal_code_prefix")),
    )
    op.create_index(
        op.f("ix_region_postal_code_prefix_region_id"),
        "region_postal_code_prefix",
        ["region_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_region_postal_code_prefix_region_id"),
        table_name="region_postal_code_prefix",
    )
    op.drop_table("region_postal_code_prefix")
    op.drop_index(op.f("ix_garage_sale_region_id"), table_name="garage_sale")
    op.drop_index(
        op.f("ix_garage_sale_garage_sale_status_id"), table_name="garage_sale"
    )
    op.drop_table("garage_sale")
    op.drop_table("region")
    op.drop_table("garage_sale_status")
