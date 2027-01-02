"""Inscriptions des vendeurs aux ventes de garage."""

from datetime import time
from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, status
from pydantic import AfterValidator, BaseModel, model_validator
from sqlalchemy import Select, select
from sqlalchemy.orm import Session
from ventes_de_garage_core.postal_code import extract_prefix
from ventes_de_garage_core.taxes import add_taxes

from ventes_de_garage_api.auth import CurrentUser, OptionalUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.fields import LongText, PostalCode, ShortText
from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatusName,
    Participation,
    ParticipationStatus,
    RegionPostalCodePrefix,
    RegistrationStatusName,
    User,
)
from ventes_de_garage_api.permissions import (
    PermissionCode,
    has_permission,
    require_permission,
)
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.routes.garage_sales import get_visible_sale

router = APIRouter(tags=["participations"])

ACTIVE_STATUSES = (RegistrationStatusName.PENDING, RegistrationStatusName.APPROVED)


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


def initial_status(fee_total: int) -> RegistrationStatusName:
    """Sans frais, il n'y a aucun paiement à attendre."""
    if fee_total == 0:
        return RegistrationStatusName.APPROVED
    return RegistrationStatusName.PENDING


def require_open_sale(
    session: Session, user: User, garage_sale_id: int
) -> tuple[GarageSale, GarageSaleStatusName]:
    """Verrouille la vente : elle ne peut pas fermer pendant l'inscription."""
    sale, sale_status = get_visible_sale(session, user, garage_sale_id, lock=True)
    if sale_status != GarageSaleStatusName.OPEN:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Cette vente de garage n'est pas ouverte aux inscriptions.",
        )
    return sale, sale_status


def _require_address_in_region(
    session: Session, postal_code: str, region_id: int
) -> None:
    prefix = session.get(RegionPostalCodePrefix, extract_prefix(postal_code))
    if prefix is None or prefix.region_id != region_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cette adresse n'est pas dans la région de la vente de garage.",
        )


def _get_own_active_participation(
    session: Session, user: User, participation_id: int
) -> tuple[Participation, RegistrationStatusName]:
    row = session.execute(
        participations_with_status()
        .where(Participation.id == participation_id, Participation.user_id == user.id)
        .with_for_update(of=Participation)
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cette inscription n'existe pas."
        )
    participation, status_name = row
    if status_name not in ACTIVE_STATUSES:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=f"Cette inscription est {status_name}."
        )
    return participation, RegistrationStatusName(status_name)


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
    # Le verrou sur la vente empêche aussi deux inscriptions simultanées.
    sale, _ = require_open_sale(session, user, garage_sale_id)
    _require_address_in_region(session, body.postal_code, sale.region_id)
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
    participation, status_name = _get_own_active_participation(
        session, user, participation_id
    )
    sale, sale_status = get_visible_sale(session, user, participation.garage_sale_id)
    if sale_status not in (GarageSaleStatusName.OPEN, GarageSaleStatusName.ONGOING):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=f"Cette vente de garage est {sale_status}."
        )
    _require_address_in_region(session, body.postal_code, sale.region_id)
    for field, value in body.model_dump().items():
        setattr(participation, field, value)
    session.commit()
    return participation_out(participation, status_name)


@router.post(
    "/participations/{participation_id}/cancel",
    responses={status.HTTP_409_CONFLICT: {"description": "Annulation impossible"}},
)
def cancel_participation(
    participation_id: int, user: CurrentUser, session: SessionDep
) -> ParticipationOut:
    """Annule une inscription qui n'est pas encore payée."""
    participation, status_name = _get_own_active_participation(
        session, user, participation_id
    )
    if status_name != RegistrationStatusName.PENDING:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Cette inscription est déjà approuvée. Contactez un responsable.",
        )
    participation.participation_status_id = reference_id(
        session, ParticipationStatus, RegistrationStatusName.CANCELLED
    )
    session.commit()
    return participation_out(participation, RegistrationStatusName.CANCELLED)
