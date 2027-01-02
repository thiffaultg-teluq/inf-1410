"""rôles et permissions

Revision ID: 5c7e2b94f1a8
Revises: 3a91c5e07d24
Create Date: 2027-01-02 10:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5c7e2b94f1a8"
down_revision: str | Sequence[str] | None = "3a91c5e07d24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BIG_INT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")

PERMISSIONS = {
    "manage_roles": "Attribuer et retirer des rôles",
    "manage_regions": "Gérer les régions",
    "manage_garage_sales": "Gérer les ventes de garage",
    "moderate_participations": "Modérer les inscriptions",
}
ROLES = [
    {
        "code": "admin",
        "title": "Administrateur",
        "description": "Gère toute la plateforme.",
    },
    {
        "code": "regional_manager",
        "title": "Responsable régional",
        "description": "Gère les ventes de garage et les inscriptions d'une région.",
    },
    {
        "code": "merchant",
        "title": "Marchand",
        "description": "Affiche son commerce sur la carte des ventes de garage.",
    },
]
ROLE_PERMISSIONS = {
    "admin": list(PERMISSIONS),
    "regional_manager": ["manage_garage_sales", "moderate_participations"],
}


def upgrade() -> None:
    permission = op.create_table(
        "permission",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permission")),
        sa.UniqueConstraint("code", name=op.f("uq_permission_code")),
    )
    role = op.create_table(
        "role",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_role")),
        sa.UniqueConstraint("code", name=op.f("uq_role_code")),
    )
    role_permission = op.create_table(
        "role_permission",
        sa.Column("role_id", BIG_INT, nullable=False),
        sa.Column("permission_id", BIG_INT, nullable=False),
        sa.ForeignKeyConstraint(
            ["role_id"], ["role.id"], name=op.f("fk_role_permission_role_id_role")
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permission.id"],
            name=op.f("fk_role_permission_permission_id_permission"),
        ),
        sa.PrimaryKeyConstraint(
            "role_id", "permission_id", name=op.f("pk_role_permission")
        ),
    )
    op.create_table(
        "user_role",
        sa.Column("id", BIG_INT, nullable=False),
        sa.Column("user_id", BIG_INT, nullable=False),
        sa.Column("role_id", BIG_INT, nullable=False),
        sa.Column("region_id", BIG_INT, nullable=True),
        sa.Column("assigned_by_user_id", BIG_INT, nullable=False),
        sa.Column("date_assigned", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["user.id"], name=op.f("fk_user_role_user_id_user")
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["role.id"], name=op.f("fk_user_role_role_id_role")
        ),
        sa.ForeignKeyConstraint(
            ["region_id"], ["region.id"], name=op.f("fk_user_role_region_id_region")
        ),
        sa.ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["user.id"],
            name=op.f("fk_user_role_assigned_by_user_id_user"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_role")),
    )
    op.create_index(op.f("ix_user_role_user_id"), "user_role", ["user_id"])

    op.bulk_insert(
        permission,
        [{"code": code, "title": title} for code, title in PERMISSIONS.items()],
    )
    op.bulk_insert(role, ROLES)
    for role_code, permission_codes in ROLE_PERMISSIONS.items():
        op.execute(
            role_permission.insert().from_select(
                ["role_id", "permission_id"],
                sa.select(role.c.id, permission.c.id)
                .join_from(role, permission, permission.c.code.in_(permission_codes))
                .where(role.c.code == role_code),
            )
        )


def downgrade() -> None:
    op.drop_index(op.f("ix_user_role_user_id"), table_name="user_role")
    op.drop_table("user_role")
    op.drop_table("role_permission")
    op.drop_table("role")
    op.drop_table("permission")
