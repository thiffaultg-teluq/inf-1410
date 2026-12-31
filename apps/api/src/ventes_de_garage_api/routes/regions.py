"""Régions desservies par la plateforme."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session
from ventes_de_garage_core.postal_code import extract_prefix

from ventes_de_garage_api.db import get_session
from ventes_de_garage_api.models import (
    DRAFT_STATUS,
    GarageSale,
    GarageSaleStatus,
    Region,
    RegionPostalCodePrefix,
)

router = APIRouter(prefix="/regions", tags=["régions"])


class RegionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class GarageSaleOut(BaseModel):
    id: int
    title: str
    status: str
    # Montants en cents, avant taxes.
    registration_fee: int
    merchant_registration_fee: int
    date_start: datetime
    date_end: datetime


@router.get(
    "/by-postal-code/{postal_code}",
    response_model=RegionOut,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Code postal non couvert"},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"description": "Code postal invalide"},
    },
)
def get_region_by_postal_code(
    postal_code: str, session: Annotated[Session, Depends(get_session)]
) -> Region:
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
    region_id: int, session: Annotated[Session, Depends(get_session)]
) -> list[GarageSaleOut]:
    """Ventes de la région, de la plus ancienne à la plus récente, sans les brouillons."""
    if session.get(Region, region_id) is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cette région n'existe pas."
        )

    rows = session.execute(
        select(GarageSale, GarageSaleStatus.name)
        .join(GarageSaleStatus, GarageSale.garage_sale_status_id == GarageSaleStatus.id)
        .where(GarageSale.region_id == region_id, GarageSaleStatus.name != DRAFT_STATUS)
        .order_by(GarageSale.date_start, GarageSale.id)
    )
    return [
        GarageSaleOut(
            id=sale.id,
            title=sale.title,
            status=status_name,
            registration_fee=sale.registration_fee,
            merchant_registration_fee=sale.merchant_registration_fee,
            date_start=sale.date_start,
            date_end=sale.date_end,
        )
        for sale, status_name in rows
    ]
