"""Compte Stripe Connect du vendeur, nécessaire pour vendre en ligne."""

from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from ventes_de_garage_api.auth import CurrentUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.models import SellerAccount
from ventes_de_garage_api.stripe_gateway import StripeDep, StripeGateway

router = APIRouter(prefix="/users/me/seller-account", tags=["compte vendeur"])


class SellerAccountOut(BaseModel):
    # Faux tant que le vendeur n'a pas commencé le formulaire de Stripe.
    created: bool
    charges_enabled: bool
    payouts_enabled: bool
    can_sell_online: bool


class OnboardingOut(BaseModel):
    # Formulaire de Stripe, où rediriger le vendeur.
    url: str


def online_seller_ids() -> Select[int]:
    """Vendeurs dont le compte Stripe est activé."""
    return select(SellerAccount.user_id).where(
        SellerAccount.charges_enabled, SellerAccount.payouts_enabled
    )


def update_seller_account(
    session: Session, stripe: StripeGateway, stripe_account_id: str
) -> None:
    """Relit l'état du compte chez Stripe (webhook account.updated).

    Les événements peuvent arriver dans le désordre : on ne se fie pas à leur contenu.
    """
    account = session.scalar(
        select(SellerAccount)
        .where(SellerAccount.stripe_account_id == stripe_account_id)
        .with_for_update()
    )
    if account is None:
        return
    capabilities = stripe.get_seller_account(stripe_account_id)
    account.charges_enabled = capabilities.charges_enabled
    account.payouts_enabled = capabilities.payouts_enabled


@router.get("")
def get_my_seller_account(user: CurrentUser, session: SessionDep) -> SellerAccountOut:
    account = session.get(SellerAccount, user.id)
    if account is None:
        return SellerAccountOut(
            created=False,
            charges_enabled=False,
            payouts_enabled=False,
            can_sell_online=False,
        )
    return SellerAccountOut(
        created=True,
        charges_enabled=account.charges_enabled,
        payouts_enabled=account.payouts_enabled,
        can_sell_online=account.charges_enabled and account.payouts_enabled,
    )


@router.post("/onboarding")
def start_onboarding(
    user: CurrentUser, session: SessionDep, stripe: StripeDep
) -> OnboardingOut:
    """Crée le compte au besoin et renvoie l'adresse du formulaire de Stripe."""
    # Verrou : deux demandes simultanées ne doivent pas créer deux comptes.
    session.refresh(user, with_for_update=True)
    account = session.get(SellerAccount, user.id)
    if account is None:
        account = SellerAccount(
            user_id=user.id,
            stripe_account_id=stripe.create_seller_account(user),
            charges_enabled=False,
            payouts_enabled=False,
            date_creation=datetime.now(UTC),
        )
        session.add(account)
        session.commit()
    return OnboardingOut(url=stripe.create_onboarding_url(account.stripe_account_id))
