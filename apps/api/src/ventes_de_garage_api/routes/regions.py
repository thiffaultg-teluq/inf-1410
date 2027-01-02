"""Régions desservies par la plateforme."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ventes_de_garage_core.postal_code import extract_prefix

from ventes_de_garage_api.auth import CurrentUser, OptionalUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.fields import ShortText
from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatus,
    GarageSaleStatusName,
    Region,
    RegionPostalCodePrefix,
    User,
)
from ventes_de_garage_api.permissions import (
    PermissionCode,
    has_permission,
    require_permission,
)
from ventes_de_garage_api.routes.garage_sales import (
    GarageSaleOut,
    garage_sale_out,
    sales_with_status,
)

router = APIRouter(prefix="/regions", tags=["régions"])

Prefix = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z][0-9][A-Za-z]$"
    ),
]


def require_region_manager(user: CurrentUser, session: SessionDep) -> User:
    require_permission(session, user, PermissionCode.MANAGE_REGIONS)
    return user


RegionManager = Annotated[User, Depends(require_region_manager)]


class RegionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class RegionIn(BaseModel):
    name: ShortText
    postal_code_prefixes: set[Prefix]


class RegionDetailOut(RegionOut):
    postal_code_prefixes: list[str]


@router.get("")
def list_regions(session: SessionDep) -> list[RegionDetailOut]:
    prefixes: dict[int, list[str]] = {}
    for prefix in session.scalars(
        select(RegionPostalCodePrefix).order_by(RegionPostalCodePrefix.prefix)
    ):
        prefixes.setdefault(prefix.region_id, []).append(prefix.prefix)
    return [
        RegionDetailOut(
            id=region.id,
            name=region.name,
            postal_code_prefixes=prefixes.get(region.id, []),
        )
        for region in session.scalars(select(Region).order_by(Region.name, Region.id))
    ]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Préfixe déjà attribué"}},
)
def create_region(
    body: RegionIn, _: RegionManager, session: SessionDep
) -> RegionDetailOut:
    region = Region(name=body.name)
    session.add(region)
    session.flush()
    return _save_region(session, region, body)


@router.put(
    "/{region_id}",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Région inexistante"},
        status.HTTP_409_CONFLICT: {"description": "Préfixe déjà attribué"},
    },
)
def update_region(
    region_id: int, body: RegionIn, _: RegionManager, session: SessionDep
) -> RegionDetailOut:
    """Remplace le nom et tous les préfixes de la région."""
    region = _get_region(session, region_id)
    session.execute(
        delete(RegionPostalCodePrefix).where(
            RegionPostalCodePrefix.region_id == region_id
        )
    )
    return _save_region(session, region, body)


@router.get(
    "/by-postal-code/{postal_code}",
    response_model=RegionOut,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Code postal non couvert"},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"description": "Code postal invalide"},
    },
)
def get_region_by_postal_code(postal_code: str, session: SessionDep) -> Region:
    try:
        prefix = extract_prefix(postal_code)
    except ValueError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)
        ) from error

    region = session.scalar(
        select(Region)
        .join(RegionPostalCodePrefix, RegionPostalCodePrefix.region_id == Region.id)
        .where(RegionPostalCodePrefix.prefix == prefix)
    )
    if region is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail=f"Aucune région ne couvre les codes postaux en {prefix}.",
        )
    return region


@router.get(
    "/{region_id}/garage-sales",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Région inexistante"}},
)
def list_garage_sales(
    region_id: int, user: OptionalUser, session: SessionDep
) -> list[GarageSaleOut]:
    """Ventes de la région, de la plus ancienne à la plus récente.

    Les brouillons sont visibles seulement par les responsables de la région.
    """
    _get_region(session, region_id)
    query = (
        sales_with_status()
        .where(GarageSale.region_id == region_id)
        .order_by(GarageSale.date_start, GarageSale.id)
    )
    if not has_permission(session, user, PermissionCode.MANAGE_GARAGE_SALES, region_id):
        query = query.where(GarageSaleStatus.name != GarageSaleStatusName.DRAFT)
    return [garage_sale_out(*row) for row in session.execute(query)]


def _get_region(session: Session, region_id: int) -> Region:
    region = session.get(Region, region_id)
    if region is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cette région n'existe pas."
        )
    return region


def _save_region(session: Session, region: Region, body: RegionIn) -> RegionDetailOut:
    region.name = body.name
    prefixes = sorted(body.postal_code_prefixes)
    session.add_all(
        RegionPostalCodePrefix(prefix=prefix, region_id=region.id)
        for prefix in prefixes
    )
    try:
        session.commit()
    except IntegrityError as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Un de ces préfixes appartient déjà à une autre région.",
        ) from error
    return RegionDetailOut(
        id=region.id, name=region.name, postal_code_prefixes=prefixes
    )
