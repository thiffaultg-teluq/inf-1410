"""Régions desservies par la plateforme."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session
from ventes_de_garage_core.postal_code import extract_prefix

from ventes_de_garage_api.db import get_session
from ventes_de_garage_api.models import Region, RegionPostalCodePrefix

router = APIRouter(prefix="/regions", tags=["régions"])


class RegionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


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
