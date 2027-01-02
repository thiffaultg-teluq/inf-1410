"""Règles communes aux inscriptions des vendeurs et des marchands."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from ventes_de_garage_core.postal_code import extract_prefix

from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatusName,
    RegionPostalCodePrefix,
    RegistrationStatusName,
    User,
)
from ventes_de_garage_api.routes.garage_sales import get_visible_sale

ACTIVE_STATUSES = (RegistrationStatusName.PENDING, RegistrationStatusName.APPROVED)


def initial_status(fee_total: int) -> RegistrationStatusName:
    """Sans frais, il n'y a aucun paiement à attendre."""
    if fee_total == 0:
        return RegistrationStatusName.APPROVED
    return RegistrationStatusName.PENDING


def require_open_sale(session: Session, user: User, garage_sale_id: int) -> GarageSale:
    """Verrouille la vente : elle ne peut pas fermer pendant l'inscription.

    Le verrou empêche aussi deux inscriptions simultanées de la même personne.
    """
    sale, sale_status = get_visible_sale(session, user, garage_sale_id, lock=True)
    if sale_status != GarageSaleStatusName.OPEN:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Cette vente de garage n'est pas ouverte aux inscriptions.",
        )
    return sale


def require_address_in_region(
    session: Session, postal_code: str, region_id: int
) -> None:
    prefix = session.get(RegionPostalCodePrefix, extract_prefix(postal_code))
    if prefix is None or prefix.region_id != region_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cette adresse n'est pas dans la région de la vente de garage.",
        )
