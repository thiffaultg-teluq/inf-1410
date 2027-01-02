"""Rôles des utilisateurs (réservé aux administrateurs, sauf ses propres rôles)."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from ventes_de_garage_api.auth import CurrentUser, normalize_email
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.models import (
    Permission,
    Region,
    Role,
    RolePermission,
    User,
    UserRole,
)
from ventes_de_garage_api.permissions import PermissionCode, require_permission
from ventes_de_garage_api.routes.users import UserOut

router = APIRouter(tags=["rôles"])


def require_role_manager(user: CurrentUser, session: SessionDep) -> User:
    require_permission(session, user, PermissionCode.MANAGE_ROLES)
    return user


RoleManager = Annotated[User, Depends(require_role_manager)]


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    title: str
    description: str


class UserRoleIn(BaseModel):
    role_code: str
    # Nul : le rôle s'applique à toutes les régions.
    region_id: int | None = None


class UserRoleOut(BaseModel):
    id: int
    role_code: str
    role_title: str
    region_id: int | None
    permissions: list[str]
    date_assigned: datetime


def _list_user_roles(session: Session, user_id: int) -> list[UserRoleOut]:
    permissions: dict[int, list[str]] = {}
    for role_id, code in session.execute(
        select(RolePermission.role_id, Permission.code)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .order_by(Permission.code)
    ):
        permissions.setdefault(role_id, []).append(code)

    rows = session.execute(
        select(UserRole, Role)
        .join(Role, Role.id == UserRole.role_id)
        .where(UserRole.user_id == user_id)
        .order_by(UserRole.id)
    )
    return [
        UserRoleOut(
            id=user_role.id,
            role_code=role.code,
            role_title=role.title,
            region_id=user_role.region_id,
            permissions=permissions.get(role.id, []),
            date_assigned=user_role.date_assigned,
        )
        for user_role, role in rows
    ]


@router.get("/users/me/roles")
def list_my_roles(user: CurrentUser, session: SessionDep) -> list[UserRoleOut]:
    """Permet au frontend d'afficher seulement les actions permises."""
    return _list_user_roles(session, user.id)


@router.get("/roles", response_model=list[RoleOut])
def list_roles(_: RoleManager, session: SessionDep) -> list[Role]:
    return list(session.scalars(select(Role).order_by(Role.id)))


@router.get("/users", response_model=list[UserOut])
def find_users(
    _: RoleManager, session: SessionDep, email: Annotated[str, Query(max_length=160)]
) -> list[User]:
    """Trouve un utilisateur par son courriel exact (liste vide s'il n'existe pas)."""
    return list(
        session.scalars(select(User).where(User.email == normalize_email(email)))
    )


@router.get("/users/{user_id}/roles")
def list_user_roles(
    user_id: int, _: RoleManager, session: SessionDep
) -> list[UserRoleOut]:
    _require_user(session, user_id)
    return _list_user_roles(session, user_id)


@router.post(
    "/users/{user_id}/roles",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Rôle déjà attribué"}},
)
def assign_role(
    user_id: int, body: UserRoleIn, manager: RoleManager, session: SessionDep
) -> list[UserRoleOut]:
    """Attribue un rôle et renvoie tous les rôles de l'utilisateur."""
    _require_user(session, user_id)
    role = session.scalar(select(Role).where(Role.code == body.role_code))
    if role is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Ce rôle n'existe pas."
        )
    if body.region_id is not None and session.get(Region, body.region_id) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Cette région n'existe pas."
        )
    # « IS NOT DISTINCT FROM » : deux régions nulles comptent comme égales.
    existing = session.scalar(
        select(UserRole.id)
        .where(
            UserRole.user_id == user_id,
            UserRole.role_id == role.id,
            UserRole.region_id.is_not_distinct_from(body.region_id),
        )
        .limit(1)
    )
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="L'utilisateur a déjà ce rôle."
        )
    session.add(
        UserRole(
            user_id=user_id,
            role_id=role.id,
            region_id=body.region_id,
            assigned_by_user_id=manager.id,
            date_assigned=datetime.now(UTC),
        )
    )
    session.commit()
    return _list_user_roles(session, user_id)


@router.delete(
    "/users/{user_id}/roles/{user_role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_409_CONFLICT: {"description": "Son propre rôle"}},
)
def remove_role(
    user_id: int, user_role_id: int, manager: RoleManager, session: SessionDep
) -> None:
    user_role = session.get(UserRole, user_role_id)
    if user_role is None or user_role.user_id != user_id:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Ce rôle n'est pas attribué."
        )
    # Évite aussi de se retrouver sans aucun administrateur.
    if user_id == manager.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Vous ne pouvez pas retirer vos propres rôles.",
        )
    session.delete(user_role)
    session.commit()


def _require_user(session: Session, user_id: int) -> None:
    if session.get(User, user_id) is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cet utilisateur n'existe pas."
        )
