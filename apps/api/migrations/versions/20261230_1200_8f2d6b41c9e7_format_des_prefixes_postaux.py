"""format des préfixes postaux

Revision ID: 8f2d6b41c9e7
Revises: 1c3a7438cba0
Create Date: 2026-12-30 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8f2d6b41c9e7"
down_revision: str | Sequence[str] | None = "1c3a7438cba0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREFIX_FORMAT_NAME = op.f("ck_region_postal_code_prefix_prefix_format")
PREFIX_FORMAT = sa.CheckConstraint(
    "prefix = upper(prefix)"
    " AND length(prefix) = 3"
    " AND substr(prefix, 1, 1) BETWEEN 'A' AND 'Z'"
    " AND substr(prefix, 2, 1) BETWEEN '0' AND '9'"
    " AND substr(prefix, 3, 1) BETWEEN 'A' AND 'Z'",
    name=PREFIX_FORMAT_NAME,
)


def upgrade() -> None:
    # batch : SQLite (tests) ne peut pas ajouter une contrainte à une table existante.
    # Sur PostgreSQL, c'est un simple ALTER TABLE.
    with op.batch_alter_table("region_postal_code_prefix") as batch_op:
        batch_op.create_check_constraint(PREFIX_FORMAT_NAME, PREFIX_FORMAT.sqltext)


def downgrade() -> None:
    # table_args : SQLite recrée la table et doit connaître la contrainte à retirer.
    with op.batch_alter_table(
        "region_postal_code_prefix", table_args=(PREFIX_FORMAT,)
    ) as batch_op:
        batch_op.drop_constraint(PREFIX_FORMAT_NAME, type_="check")
