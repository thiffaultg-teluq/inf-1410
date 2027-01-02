"""Nomme un administrateur, sans passer par l'API.

Nécessaire pour le tout premier : seul un administrateur peut attribuer des rôles.
Le compte doit déjà exister. Lancer depuis la racine du dépôt :
    uv run python -m ventes_de_garage_api.grant_admin courriel@example.com
"""

import sys
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ventes_de_garage_api.auth import normalize_email
from ventes_de_garage_api.db import SessionLocal
from ventes_de_garage_api.models import Role, User, UserRole
from ventes_de_garage_api.permissions import (
    ADMIN_ROLE,
    PermissionCode,
    has_permission,
)


def grant_admin(session: Session, email: str) -> None:
    user = session.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None:
        raise SystemExit(f"Aucun compte n'utilise le courriel {email}.")
    if has_permission(session, user, PermissionCode.MANAGE_ROLES):
        return
    role_id = session.scalars(select(Role.id).where(Role.code == ADMIN_ROLE)).one()
    session.add(
        UserRole(
            user_id=user.id,
            role_id=role_id,
            assigned_by_user_id=user.id,
            date_assigned=datetime.now(UTC),
        )
    )
    session.commit()


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(
            "Usage : python -m ventes_de_garage_api.grant_admin <courriel>"
        )
    with SessionLocal() as session:
        grant_admin(session, sys.argv[1])
    print(f"{sys.argv[1]} est administrateur.")


if __name__ == "__main__":
    main()
