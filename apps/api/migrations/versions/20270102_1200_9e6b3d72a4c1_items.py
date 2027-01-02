"""items

Revision ID: 9e6b3d72a4c1
Revises: 7d4f9a1c6e35
Create Date: 2027-01-02 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9e6b3d72a4c1"
down_revision: str | Sequence[str] | None = "7d4f9a1c6e35"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIG_INT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

CATEGORIES = [
    "Articles de cuisine",
    "Décoration",
    "Électronique",
    "Jouets et jeux",
    "Livres, musique et films",
    "Meubles",
    "Outils et jardin",
    "Sports et loisirs",
    "Vêtements et accessoires",
    "Autres",
]


def upgrade() -> None:
    category = op.create_table(
        "category",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("name", sa.String(length=96), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_category")),
    )
    op.bulk_insert(category, [{"name": name} for name in CATEGORIES])
    item_status = op.create_table(
        "item_status",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("name", sa.String(length=56), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_status")),
    )
    op.bulk_insert(
        item_status,
        [
            {"name": "disponible"},
            {"name": "réservé"},
            {"name": "vendu"},
            {"name": "retiré"},
        ],
    )
    op.create_table(
        "keyword",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("label", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_keyword")),
        sa.UniqueConstraint("label", name=op.f("uq_keyword_label")),
    )
    op.create_table(
        "item",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("user_id", BIG_INT, nullable=False),
        sa.Column("category_id", BIG_INT, nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("condition", sa.String(length=20), nullable=False),
        sa.Column("item_status_id", BIG_INT, nullable=False),
        sa.Column("sale_mode", sa.String(length=20), nullable=False),
        sa.Column("date_creation", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_item_user_id_user")
        ),
        sa.ForeignKeyConstraint(
            ["category_id"], ["category.id"], name=op.f("fk_item_category_id_category")
        ),
        sa.ForeignKeyConstraint(
            ["item_status_id"],
            ["item_status.id"],
            name=op.f("fk_item_item_status_id_item_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item")),
    )
    op.create_index(op.f("ix_item_user_id"), "item", ["user_id"])
    op.create_index(op.f("ix_item_category_id"), "item", ["category_id"])
    op.create_table(
        "item_participation",
        sa.Column("item_id", BIG_INT, nullable=False),
        sa.Column("participation_id", BIG_INT, nullable=False),
        sa.Column("date_added", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["item_id"], ["item.id"], name=op.f("fk_item_participation_item_id_item")
        ),
        sa.ForeignKeyConstraint(
            ["participation_id"],
            ["participation.id"],
            name=op.f("fk_item_participation_participation_id_participation"),
        ),
        sa.PrimaryKeyConstraint(
            "item_id", "participation_id", name=op.f("pk_item_participation")
        ),
    )
    op.create_index(
        op.f("ix_item_participation_participation_id"),
        "item_participation",
        ["participation_id"],
    )
    op.create_table(
        "item_photo",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("item_id", BIG_INT, nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("sort_order", sa.SmallInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["item_id"], ["item.id"], name=op.f("fk_item_photo_item_id_item")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_photo")),
    )
    op.create_index(op.f("ix_item_photo_item_id"), "item_photo", ["item_id"])
    op.create_table(
        "item_keyword",
        sa.Column("item_id", BIG_INT, nullable=False),
        sa.Column("keyword_id", BIG_INT, nullable=False),
        sa.ForeignKeyConstraint(
            ["item_id"], ["item.id"], name=op.f("fk_item_keyword_item_id_item")
        ),
        sa.ForeignKeyConstraint(
            ["keyword_id"],
            ["keyword.id"],
            name=op.f("fk_item_keyword_keyword_id_keyword"),
        ),
        sa.PrimaryKeyConstraint("item_id", "keyword_id", name=op.f("pk_item_keyword")),
    )
    op.create_index(op.f("ix_item_keyword_keyword_id"), "item_keyword", ["keyword_id"])


def downgrade() -> None:
    for table in (
        "item_keyword",
        "item_photo",
        "item_participation",
        "item",
        "keyword",
        "item_status",
        "category",
    ):
        # Supprime aussi les index de la table.
        op.drop_table(table)
