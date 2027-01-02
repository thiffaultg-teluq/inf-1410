"""Règles communes aux inscriptions des vendeurs et des marchands."""

from typing import Annotated

from fastapi import HTTPException, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy.orm import Session
from ventes_de_garage_core.postal_code import extract_prefix

from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatusName,
    RegionPostalCodePrefix,
    RegistrationStatusName,
    User,
)
from ventes_de_garage_api.permissions import PermissionCode, require_permission
from ventes_de_garage_api.registration_payments import (
    ACTIVE_STATUSES,
    Registration,
    close_registration,
    start_checkout,
)
from ventes_de_garage_api.routes.garage_sales import get_visible_sale
from ventes_de_garage_api.stripe_gateway import StripeGateway


class RefusalIn(BaseModel):
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
    ]


class CheckoutOut(BaseModel):
    payment_id: int
    # Page de paiement de Stripe, où rediriger l'utilisateur.
    url: str


def initial_status(fee_total: int) -> RegistrationStatusName:
    """Sans frais, il n'y a aucun paiement à attendre."""
    if fee_total == 0:
        return RegistrationStatusName.APPROVED
    return RegistrationStatusName.PENDING


def require_open_sale(
    session: Session, user: User, garage_sale_id: int, *, lock: bool = True
) -> GarageSale:
    """Verrouille la vente : elle ne peut pas fermer pendant l'inscription.

    Le verrou empêche aussi deux inscriptions simultanées de la même personne.
    """
    sale, sale_status = get_visible_sale(session, user, garage_sale_id, lock=lock)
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


def require_active(status_name: str) -> None:
    if status_name not in ACTIVE_STATUSES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=f"Cette inscription est {status_name}."
        )


def require_unpaid(status_name: str) -> None:
    if status_name != RegistrationStatusName.PENDING:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Cette inscription est déjà approuvée. Contactez un responsable.",
        )


def pay(
    session: Session,
    stripe: StripeGateway,
    user: User,
    registration: Registration,
    status_name: str,
) -> CheckoutOut:
    """Ouvre la page de paiement d'une inscription verrouillée."""
    require_unpaid(status_name)
    # Pas de verrou sur la vente pendant l'appel à Stripe : si elle est annulée
    # entre-temps, l'annulation attend l'inscription et ferme la page de paiement.
    require_open_sale(session, user, registration.garage_sale_id, lock=False)
    payment, checkout = start_checkout(session, stripe, user, registration)
    return CheckoutOut(payment_id=payment.id, url=checkout.url)


def refuse(
    session: Session,
    stripe: StripeGateway,
    moderator: User,
    registration: Registration,
    status_name: str,
    reason: str,
) -> None:
    """Refuse une inscription verrouillée et rembourse les frais payés."""
    sale = session.get_one(GarageSale, registration.garage_sale_id)
    require_permission(
        session, moderator, PermissionCode.MODERATE_PARTICIPATIONS, sale.region_id
    )
    require_active(status_name)
    close_registration(
        session,
        stripe,
        registration,
        RegistrationStatusName.REFUSED,
        reason=reason,
        requested_by=moderator,
    )
