"""Ventes de garage : consultation publique et gestion par les responsables."""

from datetime import datetime
from typing import Self

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, model_validator
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from ventes_de_garage_api.auth import CurrentUser, OptionalUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.fields import Cents, ShortText, UtcDate
from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatus,
    GarageSaleStatusName,
    Region,
    User,
)
from ventes_de_garage_api.permissions import (
    PermissionCode,
    has_permission,
    require_permission,
)
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.registration_payments import cancel_sale_registrations
from ventes_de_garage_api.stripe_gateway import StripeDep

router = APIRouter(prefix="/garage-sales", tags=["ventes de garage"])

# Une vente terminée ou annulée ne change plus.
NEXT_STATUSES = {
    GarageSaleStatusName.DRAFT: {
        GarageSaleStatusName.OPEN,
        GarageSaleStatusName.CANCELLED,
    },
    GarageSaleStatusName.OPEN: {
        GarageSaleStatusName.ONGOING,
        GarageSaleStatusName.CANCELLED,
    },
    GarageSaleStatusName.ONGOING: {
        GarageSaleStatusName.ENDED,
        GarageSaleStatusName.CANCELLED,
    },
    GarageSaleStatusName.ENDED: set(),
    GarageSaleStatusName.CANCELLED: set(),
}


class GarageSaleIn(BaseModel):
    title: ShortText
    # Montants en cents, avant taxes.
    registration_fee: Cents
    merchant_registration_fee: Cents
    date_start: UtcDate
    date_end: UtcDate

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if self.date_end <= self.date_start:
            raise ValueError("La fin doit être après le début.")
        return self


class GarageSaleCreateIn(GarageSaleIn):
    region_id: int


class GarageSaleStatusIn(BaseModel):
    status: GarageSaleStatusName


class GarageSaleOut(BaseModel):
    id: int
    region_id: int
    title: str
    status: str
    # Montants en cents, avant taxes.
    registration_fee: int
    merchant_registration_fee: int
    date_start: datetime
    date_end: datetime


def sales_with_status() -> Select[GarageSale, str]:
    return select(GarageSale, GarageSaleStatus.name).join(
        GarageSaleStatus, GarageSale.garage_sale_status_id == GarageSaleStatus.id
    )


def garage_sale_out(sale: GarageSale, status_name: str) -> GarageSaleOut:
    return GarageSaleOut(
        id=sale.id,
        region_id=sale.region_id,
        title=sale.title,
        status=status_name,
        registration_fee=sale.registration_fee,
        merchant_registration_fee=sale.merchant_registration_fee,
        date_start=sale.date_start,
        date_end=sale.date_end,
    )


def get_visible_sale(
    session: Session, user: User | None, garage_sale_id: int, *, lock: bool = False
) -> tuple[GarageSale, GarageSaleStatusName]:
    """Vente et son statut. 404 si elle n'existe pas ou si c'est un brouillon caché.

    Avec lock, la vente ne peut pas changer jusqu'à la fin de la transaction.
    """
    query = sales_with_status().where(GarageSale.id == garage_sale_id)
    if lock:
        query = query.with_for_update(of=GarageSale)
    row = session.execute(query).one_or_none()
    if row is not None:
        sale, status_name = row
        if status_name != GarageSaleStatusName.DRAFT or has_permission(
            session, user, PermissionCode.MANAGE_GARAGE_SALES, sale.region_id
        ):
            return sale, GarageSaleStatusName(status_name)
    raise HTTPException(
        status.HTTP_404_NOT_FOUND, detail="Cette vente de garage n'existe pas."
    )


def _get_managed_sale(
    session: Session, user: User, garage_sale_id: int
) -> tuple[GarageSale, GarageSaleStatusName]:
    sale, current = get_visible_sale(session, user, garage_sale_id, lock=True)
    require_permission(
        session, user, PermissionCode.MANAGE_GARAGE_SALES, sale.region_id
    )
    return sale, current


@router.get("/{garage_sale_id}")
def get_garage_sale(
    garage_sale_id: int, user: OptionalUser, session: SessionDep
) -> GarageSaleOut:
    return garage_sale_out(*get_visible_sale(session, user, garage_sale_id))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_garage_sale(
    body: GarageSaleCreateIn, user: CurrentUser, session: SessionDep
) -> GarageSaleOut:
    """Crée la vente à l'état de brouillon."""
    require_permission(
        session, user, PermissionCode.MANAGE_GARAGE_SALES, body.region_id
    )
    if session.get(Region, body.region_id) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Cette région n'existe pas."
        )
    sale = GarageSale(
        **body.model_dump(),
        garage_sale_status_id=reference_id(
            session, GarageSaleStatus, GarageSaleStatusName.DRAFT
        ),
    )
    session.add(sale)
    session.commit()
    return garage_sale_out(sale, GarageSaleStatusName.DRAFT)


@router.put(
    "/{garage_sale_id}",
    responses={status.HTTP_409_CONFLICT: {"description": "Vente terminée ou annulée"}},
)
def update_garage_sale(
    garage_sale_id: int, body: GarageSaleIn, user: CurrentUser, session: SessionDep
) -> GarageSaleOut:
    sale, current = _get_managed_sale(session, user, garage_sale_id)
    if not NEXT_STATUSES[current]:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Une vente au statut « {current} » ne peut plus être modifiée.",
        )
    for field, value in body.model_dump().items():
        setattr(sale, field, value)
    session.commit()
    return garage_sale_out(sale, current)


@router.put(
    "/{garage_sale_id}/status",
    responses={status.HTTP_409_CONFLICT: {"description": "Changement impossible"}},
)
def change_garage_sale_status(
    garage_sale_id: int,
    body: GarageSaleStatusIn,
    user: CurrentUser,
    session: SessionDep,
    stripe: StripeDep,
) -> GarageSaleOut:
    """Change le statut. Annuler la vente annule et rembourse aussi les inscriptions.

    Si un remboursement échoue, refaire la même demande pour terminer les autres.
    """
    sale, current = _get_managed_sale(session, user, garage_sale_id)
    resumed = current == body.status == GarageSaleStatusName.CANCELLED
    if body.status not in NEXT_STATUSES[current] and not resumed:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Une vente au statut « {current} » ne peut pas passer à "
            f"« {body.status} ».",
        )
    sale.garage_sale_status_id = reference_id(session, GarageSaleStatus, body.status)
    session.commit()
    if body.status == GarageSaleStatusName.CANCELLED:
        cancel_sale_registrations(session, stripe, sale, user)
    return garage_sale_out(sale, body.status)
