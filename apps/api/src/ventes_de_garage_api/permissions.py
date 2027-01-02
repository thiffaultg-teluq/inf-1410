"""Vérification des permissions accordées par les rôles."""

from enum import StrEnum

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ventes_de_garage_api.models import Permission, RolePermission, User, UserRole

ADMIN_ROLE = "admin"
MERCHANT_ROLE = "merchant"


class PermissionCode(StrEnum):
    """Mêmes codes que dans la table permission, remplie par la migration."""

    MANAGE_ROLES = "manage_roles"
    MANAGE_REGIONS = "manage_regions"
    MANAGE_GARAGE_SALES = "manage_garage_sales"
    MODERATE_PARTICIPATIONS = "moderate_participations"


def has_permission(
    session: Session,
    user: User | None,
    code: PermissionCode,
    region_id: int | None = None,
) -> bool:
    """Indique si un rôle de l'utilisateur lui accorde la permission.

    Avec region_id, un rôle limité à cette région suffit. Sans region_id, l'action
    touche toute la plateforme : il faut un rôle sans limite de région.
    """
    if user is None:
        return False
    everywhere = UserRole.region_id.is_(None)
    scope = (
        everywhere
        if region_id is None
        else or_(everywhere, UserRole.region_id == region_id)
    )
    found = session.scalar(
        select(UserRole.id)
        .join(RolePermission, RolePermission.role_id == UserRole.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(UserRole.user_id == user.id, Permission.code == code, scope)
        .limit(1)
    )
    return found is not None


def require_permission(
    session: Session,
    user: User,
    code: PermissionCode,
    region_id: int | None = None,
) -> None:
    if not has_permission(session, user, code, region_id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Vous n'avez pas la permission de faire cette action.",
        )
