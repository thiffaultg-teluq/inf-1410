"""Inscriptions des vendeurs aux ventes de garage."""

from datetime import time
from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, status
from pydantic import AfterValidator, BaseModel, model_validator
from sqlalchemy import Select, select
from sqlalchemy.orm import Session
from ventes_de_garage_core.taxes import add_taxes

from ventes_de_garage_api.auth import CurrentUser, OptionalUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.fields import LongText, PostalCode, ShortText
from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatusName,
    Participation,
    ParticipationStatus,
    RegistrationStatusName,
    User,
)
from ventes_de_garage_api.permissions import (
    PermissionCode,
    has_permission,
    require_permission,
)
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.registration_payments import close_registration
from ventes_de_garage_api.registrations import (
    ACTIVE_STATUSES,
    CheckoutOut,
    RefusalIn,
    initial_status,
    pay,
    refuse,
    require_active,
    require_address_in_region,
    require_open_sale,
    require_unpaid,
)
from ventes_de_garage_api.routes.garage_sales import get_visible_sale
from ventes_de_garage_api.stripe_gateway import StripeDep

router = APIRouter(tags=["participations"])


def _without_timezone(value: time) -> time:
    if value.tzinfo is not None:
        raise ValueError("L'heure doit être locale, sans fuseau horaire.")
    return value


LocalTime = Annotated[time, AfterValidator(_without_timezone)]


class ParticipationIn(BaseModel):
    address: ShortText
    postal_code: PostalCode
    hour_opening: LocalTime
    hour_closing: LocalTime
    description: LongText = ""

    @model_validator(mode="after")
    def check_hours(self) -> Self:
        if self.hour_closing <= self.hour_opening:
            raise ValueError("La fermeture doit être après l'ouverture.")
        return self


class ParticipationPublicOut(BaseModel):
    """Ce que tout le monde voit sur la carte."""

    id: int
    garage_sale_id: int
    address: str
    postal_code: str
    hour_opening: time
    hour_closing: time
    description: str


class ParticipationOut(ParticipationPublicOut):
    """Ce que voient le vendeur et les responsables."""

    user_id: int
    status: str
    # Montants en cents.
    fee_subtotal: int
    fee_gst: int
    fee_qst: int
    fee_total: int


def participations_with_status() -> Select[Participation, str]:
    return (
        select(Participation, ParticipationStatus.name)
        .join(
            ParticipationStatus,
            Participation.participation_status_id == ParticipationStatus.id,
        )
        .order_by(Participation.id)
    )


def participation_out(
    participation: Participation, status_name: str
) -> ParticipationOut:
    return ParticipationOut(
        **_public_out(participation).model_dump(),
        user_id=participation.user_id,
        status=status_name,
        fee_subtotal=participation.fee_subtotal,
        fee_gst=participation.fee_gst,
        fee_qst=participation.fee_qst,
        fee_total=participation.fee_total,
    )


def _public_out(participation: Participation) -> ParticipationPublicOut:
    return ParticipationPublicOut(
        id=participation.id,
        garage_sale_id=participation.garage_sale_id,
        address=participation.address,
        postal_code=participation.postal_code,
        hour_opening=participation.hour_opening,
        hour_closing=participation.hour_closing,
        description=participation.description,
    )


def _lock_participation(
    session: Session, participation_id: int, owner: User | None = None
) -> tuple[Participation, str]:
    """Verrouille l'inscription. Avec owner, seulement si elle lui appartient."""
    query = (
        participations_with_status()
        .where(Participation.id == participation_id)
        .with_for_update(of=Participation)
    )
    if owner is not None:
        query = query.where(Participation.user_id == owner.id)
    row = session.execute(query).tuples().one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cette inscription n'existe pas."
        )
    return row


@router.get("/garage-sales/{garage_sale_id}/participations")
def list_public_participations(
    garage_sale_id: int, user: OptionalUser, session: SessionDep
) -> list[ParticipationPublicOut]:
    """Inscriptions approuvées, à afficher sur la carte."""
    get_visible_sale(session, user, garage_sale_id)
    rows = session.execute(
        participations_with_status().where(
            Participation.garage_sale_id == garage_sale_id,
            ParticipationStatus.name == RegistrationStatusName.APPROVED,
        )
    )
    return [_public_out(participation) for participation, _ in rows]


@router.get("/garage-sales/{garage_sale_id}/participations/all")
def list_all_participations(
    garage_sale_id: int, user: CurrentUser, session: SessionDep
) -> list[ParticipationOut]:
    """Toutes les inscriptions, peu importe leur statut (responsables seulement)."""
    sale, _ = get_visible_sale(session, user, garage_sale_id)
    require_permission(
        session, user, PermissionCode.MODERATE_PARTICIPATIONS, sale.region_id
    )
    rows = session.execute(
        participations_with_status().where(
            Participation.garage_sale_id == garage_sale_id
        )
    )
    return [participation_out(*row) for row in rows]


@router.post(
    "/garage-sales/{garage_sale_id}/participations",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Inscription impossible"}},
)
def create_participation(
    garage_sale_id: int,
    body: ParticipationIn,
    user: CurrentUser,
    session: SessionDep,
) -> ParticipationOut:
    """Inscrit l'utilisateur. Les frais sont calculés et figés maintenant."""
    sale = require_open_sale(session, user, garage_sale_id)
    require_address_in_region(session, body.postal_code, sale.region_id)
    already_registered = session.execute(
        participations_with_status()
        .where(
            Participation.user_id == user.id,
            Participation.garage_sale_id == garage_sale_id,
            ParticipationStatus.name.in_(ACTIVE_STATUSES),
        )
        .limit(1)
    ).first()
    if already_registered is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Vous êtes déjà inscrit à cette vente de garage.",
        )
    fees = add_taxes(sale.registration_fee)
    status_name = initial_status(fees.total)
    participation = Participation(
        **body.model_dump(),
        user_id=user.id,
        garage_sale_id=garage_sale_id,
        participation_status_id=reference_id(session, ParticipationStatus, status_name),
        fee_subtotal=fees.subtotal,
        fee_gst=fees.gst,
        fee_qst=fees.qst,
        fee_total=fees.total,
    )
    session.add(participation)
    session.commit()
    return participation_out(participation, status_name)


@router.get("/users/me/participations")
def list_my_participations(
    user: CurrentUser, session: SessionDep
) -> list[ParticipationOut]:
    rows = session.execute(
        participations_with_status().where(Participation.user_id == user.id)
    )
    return [participation_out(*row) for row in rows]


@router.get("/participations/{participation_id}")
def get_participation(
    participation_id: int, user: CurrentUser, session: SessionDep
) -> ParticipationOut:
    """Détail, pour le vendeur ou un responsable de la région."""
    row = session.execute(
        participations_with_status().where(Participation.id == participation_id)
    ).one_or_none()
    if row is not None:
        participation, status_name = row
        sale = session.get_one(GarageSale, participation.garage_sale_id)
        if participation.user_id == user.id or has_permission(
            session, user, PermissionCode.MODERATE_PARTICIPATIONS, sale.region_id
        ):
            return participation_out(participation, status_name)
    raise HTTPException(
        status.HTTP_404_NOT_FOUND, detail="Cette inscription n'existe pas."
    )


@router.put(
    "/participations/{participation_id}",
    responses={status.HTTP_409_CONFLICT: {"description": "Modification impossible"}},
)
def update_participation(
    participation_id: int,
    body: ParticipationIn,
    user: CurrentUser,
    session: SessionDep,
) -> ParticipationOut:
    participation, status_name = _lock_participation(session, participation_id, user)
    require_active(status_name)
    sale, sale_status = get_visible_sale(session, user, participation.garage_sale_id)
    if sale_status not in (GarageSaleStatusName.OPEN, GarageSaleStatusName.ONGOING):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=f"Cette vente de garage est {sale_status}."
        )
    require_address_in_region(session, body.postal_code, sale.region_id)
    for field, value in body.model_dump().items():
        setattr(participation, field, value)
    session.commit()
    return participation_out(participation, status_name)


@router.post(
    "/participations/{participation_id}/cancel",
    responses={status.HTTP_409_CONFLICT: {"description": "Annulation impossible"}},
)
def cancel_participation(
    participation_id: int, user: CurrentUser, session: SessionDep, stripe: StripeDep
) -> ParticipationOut:
    """Annule une inscription qui n'est pas encore payée."""
    participation, status_name = _lock_participation(session, participation_id, user)
    require_active(status_name)
    require_unpaid(status_name)
    close_registration(
        session,
        stripe,
        participation,
        RegistrationStatusName.CANCELLED,
        reason="Annulée par le vendeur",
        requested_by=user,
    )
    return participation_out(participation, RegistrationStatusName.CANCELLED)


@router.post(
    "/participations/{participation_id}/checkout",
    responses={status.HTTP_409_CONFLICT: {"description": "Paiement impossible"}},
)
def pay_participation(
    participation_id: int, user: CurrentUser, session: SessionDep, stripe: StripeDep
) -> CheckoutOut:
    """Ouvre une page de paiement Stripe pour les frais d'inscription."""
    participation, status_name = _lock_participation(session, participation_id, user)
    require_active(status_name)
    return pay(session, stripe, user, participation, status_name)


@router.post(
    "/participations/{participation_id}/refuse",
    responses={status.HTTP_409_CONFLICT: {"description": "Inscription inactive"}},
)
def refuse_participation(
    participation_id: int,
    body: RefusalIn,
    user: CurrentUser,
    session: SessionDep,
    stripe: StripeDep,
) -> ParticipationOut:
    """Refuse l'inscription et rembourse les frais payés (responsables seulement)."""
    participation, status_name = _lock_participation(session, participation_id)
    refuse(session, stripe, user, participation, status_name, body.reason)
    return participation_out(participation, RegistrationStatusName.REFUSED)
