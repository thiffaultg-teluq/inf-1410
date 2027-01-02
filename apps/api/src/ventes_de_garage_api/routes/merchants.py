"""Marchands locaux et leurs inscriptions aux ventes de garage."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import Select, select
from sqlalchemy.orm import Session
from ventes_de_garage_core.taxes import add_taxes

from ventes_de_garage_api.auth import CurrentUser, OptionalUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.fields import (
    ImageUrl,
    LongText,
    PostalCode,
    ShortText,
    WebsiteUrl,
)
from ventes_de_garage_api.models import (
    GarageSaleStatusName,
    Merchant,
    MerchantParticipation,
    MerchantParticipationStatus,
    MerchantType,
    RegistrationStatusName,
    Role,
    User,
    UserRole,
)
from ventes_de_garage_api.permissions import (
    MERCHANT_ROLE,
    PermissionCode,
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

router = APIRouter(tags=["marchands"])


class MerchantTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class MerchantIn(BaseModel):
    merchant_type_id: int
    name: ShortText
    description: LongText = ""
    address: ShortText
    postal_code: PostalCode
    phone: (
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)
        ]
        | None
    ) = None
    website: WebsiteUrl | None = None
    logo_url: ImageUrl | None = None


class MerchantOut(BaseModel):
    id: int
    merchant_type: MerchantTypeOut
    name: str
    description: str
    address: str
    postal_code: str
    phone: str | None
    website: str | None
    logo_url: str | None


class MerchantParticipationIn(BaseModel):
    """Ce que le marchand affiche sur la carte de la vente de garage."""

    banner_url: ImageUrl | None = None
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=255)
    ] = ""


class MerchantParticipationCreateIn(MerchantParticipationIn):
    merchant_id: int


class MerchantParticipationPublicOut(BaseModel):
    id: int
    garage_sale_id: int
    merchant: MerchantOut
    banner_url: str | None
    message: str


class MerchantParticipationOut(MerchantParticipationPublicOut):
    """Ce que voient le marchand et les responsables."""

    status: str
    # Montants en cents.
    fee_subtotal: int
    fee_gst: int
    fee_qst: int
    fee_total: int
    date_creation: datetime


def merchant_participations_with_details() -> Select[
    MerchantParticipation, str, Merchant, MerchantType
]:
    return (
        select(
            MerchantParticipation,
            MerchantParticipationStatus.name,
            Merchant,
            MerchantType,
        )
        .join(
            MerchantParticipationStatus,
            MerchantParticipation.merchant_participation_status_id
            == MerchantParticipationStatus.id,
        )
        .join(Merchant, MerchantParticipation.merchant_id == Merchant.id)
        .join(MerchantType, Merchant.merchant_type_id == MerchantType.id)
        .order_by(MerchantParticipation.id)
    )


def _merchant_out(merchant: Merchant, merchant_type: MerchantType) -> MerchantOut:
    return MerchantOut(
        id=merchant.id,
        merchant_type=MerchantTypeOut.model_validate(merchant_type),
        name=merchant.name,
        description=merchant.description,
        address=merchant.address,
        postal_code=merchant.postal_code,
        phone=merchant.phone,
        website=merchant.website,
        logo_url=merchant.logo_url,
    )


def _public_out(
    participation: MerchantParticipation,
    merchant: Merchant,
    merchant_type: MerchantType,
) -> MerchantParticipationPublicOut:
    return MerchantParticipationPublicOut(
        id=participation.id,
        garage_sale_id=participation.garage_sale_id,
        merchant=_merchant_out(merchant, merchant_type),
        banner_url=participation.banner_url,
        message=participation.message,
    )


def merchant_participation_out(
    participation: MerchantParticipation,
    status_name: str,
    merchant: Merchant,
    merchant_type: MerchantType,
) -> MerchantParticipationOut:
    return MerchantParticipationOut(
        **dict(_public_out(participation, merchant, merchant_type)),
        status=status_name,
        fee_subtotal=participation.fee_subtotal,
        fee_gst=participation.fee_gst,
        fee_qst=participation.fee_qst,
        fee_total=participation.fee_total,
        date_creation=participation.date_creation,
    )


def _require_merchant_type(session: Session, merchant_type_id: int) -> MerchantType:
    merchant_type = session.get(MerchantType, merchant_type_id)
    if merchant_type is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Ce type de commerce n'existe pas.",
        )
    return merchant_type


def _get_own_merchant(session: Session, user: User, merchant_id: int) -> Merchant:
    merchant = session.get(Merchant, merchant_id)
    if merchant is None or merchant.owner_user_id != user.id:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Ce commerce n'existe pas."
        )
    return merchant


def _lock_participation(
    session: Session, participation_id: int, owner: User | None = None
) -> tuple[MerchantParticipation, str, Merchant, MerchantType]:
    """Verrouille l'inscription. Avec owner, seulement si elle lui appartient."""
    query = (
        merchant_participations_with_details()
        .where(MerchantParticipation.id == participation_id)
        .with_for_update(of=MerchantParticipation)
    )
    if owner is not None:
        query = query.where(Merchant.owner_user_id == owner.id)
    row = session.execute(query).tuples().one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cette inscription n'existe pas."
        )
    return row


def _grant_merchant_role(session: Session, user: User) -> None:
    role_id = session.scalars(select(Role.id).where(Role.code == MERCHANT_ROLE)).one()
    existing = session.scalar(
        select(UserRole.id)
        .where(UserRole.user_id == user.id, UserRole.role_id == role_id)
        .limit(1)
    )
    if existing is None:
        session.add(
            UserRole(
                user_id=user.id,
                role_id=role_id,
                assigned_by_user_id=user.id,
                date_assigned=datetime.now(UTC),
            )
        )


@router.get("/merchant-types", response_model=list[MerchantTypeOut])
def list_merchant_types(session: SessionDep) -> list[MerchantType]:
    return list(session.scalars(select(MerchantType).order_by(MerchantType.id)))


@router.get("/users/me/merchants")
def list_my_merchants(user: CurrentUser, session: SessionDep) -> list[MerchantOut]:
    rows = session.execute(
        select(Merchant, MerchantType)
        .join(MerchantType, Merchant.merchant_type_id == MerchantType.id)
        .where(Merchant.owner_user_id == user.id)
        .order_by(Merchant.id)
    )
    return [_merchant_out(*row) for row in rows]


@router.post("/merchants", status_code=status.HTTP_201_CREATED)
def create_merchant(
    body: MerchantIn, user: CurrentUser, session: SessionDep
) -> MerchantOut:
    """Crée le commerce et donne le rôle « marchand » à son propriétaire."""
    merchant_type = _require_merchant_type(session, body.merchant_type_id)
    merchant = Merchant(
        **body.model_dump(), owner_user_id=user.id, date_creation=datetime.now(UTC)
    )
    session.add(merchant)
    _grant_merchant_role(session, user)
    session.commit()
    return _merchant_out(merchant, merchant_type)


@router.put("/merchants/{merchant_id}")
def update_merchant(
    merchant_id: int, body: MerchantIn, user: CurrentUser, session: SessionDep
) -> MerchantOut:
    merchant = _get_own_merchant(session, user, merchant_id)
    merchant_type = _require_merchant_type(session, body.merchant_type_id)
    for field, value in body.model_dump().items():
        setattr(merchant, field, value)
    session.commit()
    return _merchant_out(merchant, merchant_type)


@router.get("/garage-sales/{garage_sale_id}/merchant-participations")
def list_public_merchant_participations(
    garage_sale_id: int, user: OptionalUser, session: SessionDep
) -> list[MerchantParticipationPublicOut]:
    """Marchands approuvés, à afficher sur la carte."""
    get_visible_sale(session, user, garage_sale_id)
    rows = session.execute(
        merchant_participations_with_details().where(
            MerchantParticipation.garage_sale_id == garage_sale_id,
            MerchantParticipationStatus.name == RegistrationStatusName.APPROVED,
        )
    )
    return [
        _public_out(participation, merchant, merchant_type)
        for participation, _, merchant, merchant_type in rows
    ]


@router.get("/garage-sales/{garage_sale_id}/merchant-participations/all")
def list_all_merchant_participations(
    garage_sale_id: int, user: CurrentUser, session: SessionDep
) -> list[MerchantParticipationOut]:
    """Toutes les inscriptions, peu importe leur statut (responsables seulement)."""
    sale, _ = get_visible_sale(session, user, garage_sale_id)
    require_permission(
        session, user, PermissionCode.MODERATE_PARTICIPATIONS, sale.region_id
    )
    rows = session.execute(
        merchant_participations_with_details().where(
            MerchantParticipation.garage_sale_id == garage_sale_id
        )
    )
    return [merchant_participation_out(*row) for row in rows]


@router.post(
    "/garage-sales/{garage_sale_id}/merchant-participations",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Inscription impossible"}},
)
def create_merchant_participation(
    garage_sale_id: int,
    body: MerchantParticipationCreateIn,
    user: CurrentUser,
    session: SessionDep,
) -> MerchantParticipationOut:
    """Inscrit le commerce. Les frais sont calculés et figés maintenant."""
    merchant = _get_own_merchant(session, user, body.merchant_id)
    sale = require_open_sale(session, user, garage_sale_id)
    require_address_in_region(session, merchant.postal_code, sale.region_id)
    already_registered = session.execute(
        merchant_participations_with_details()
        .where(
            MerchantParticipation.merchant_id == merchant.id,
            MerchantParticipation.garage_sale_id == garage_sale_id,
            MerchantParticipationStatus.name.in_(ACTIVE_STATUSES),
        )
        .limit(1)
    ).first()
    if already_registered is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Ce commerce est déjà inscrit à cette vente de garage.",
        )
    fees = add_taxes(sale.merchant_registration_fee)
    status_name = initial_status(fees.total)
    participation = MerchantParticipation(
        **body.model_dump(),
        garage_sale_id=garage_sale_id,
        merchant_participation_status_id=reference_id(
            session, MerchantParticipationStatus, status_name
        ),
        fee_subtotal=fees.subtotal,
        fee_gst=fees.gst,
        fee_qst=fees.qst,
        fee_total=fees.total,
        date_creation=datetime.now(UTC),
    )
    session.add(participation)
    session.commit()
    return merchant_participation_out(
        participation,
        status_name,
        merchant,
        session.get_one(MerchantType, merchant.merchant_type_id),
    )


@router.get("/users/me/merchant-participations")
def list_my_merchant_participations(
    user: CurrentUser, session: SessionDep
) -> list[MerchantParticipationOut]:
    rows = session.execute(
        merchant_participations_with_details().where(Merchant.owner_user_id == user.id)
    )
    return [merchant_participation_out(*row) for row in rows]


@router.put(
    "/merchant-participations/{participation_id}",
    responses={status.HTTP_409_CONFLICT: {"description": "Modification impossible"}},
)
def update_merchant_participation(
    participation_id: int,
    body: MerchantParticipationIn,
    user: CurrentUser,
    session: SessionDep,
) -> MerchantParticipationOut:
    """Change la bannière et le message."""
    row = _lock_participation(session, participation_id, user)
    participation, status_name, _, _ = row
    require_active(status_name)
    _, sale_status = get_visible_sale(session, user, participation.garage_sale_id)
    if sale_status not in (GarageSaleStatusName.OPEN, GarageSaleStatusName.ONGOING):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail=f"Cette vente de garage est {sale_status}."
        )
    participation.banner_url = body.banner_url
    participation.message = body.message
    session.commit()
    return merchant_participation_out(*row)


@router.post(
    "/merchant-participations/{participation_id}/cancel",
    responses={status.HTTP_409_CONFLICT: {"description": "Annulation impossible"}},
)
def cancel_merchant_participation(
    participation_id: int, user: CurrentUser, session: SessionDep, stripe: StripeDep
) -> MerchantParticipationOut:
    """Annule une inscription qui n'est pas encore payée."""
    participation, status_name, merchant, merchant_type = _lock_participation(
        session, participation_id, user
    )
    require_active(status_name)
    require_unpaid(status_name)
    close_registration(
        session,
        stripe,
        participation,
        RegistrationStatusName.CANCELLED,
        reason="Annulée par le marchand",
        requested_by=user,
    )
    return merchant_participation_out(
        participation, RegistrationStatusName.CANCELLED, merchant, merchant_type
    )


@router.post(
    "/merchant-participations/{participation_id}/checkout",
    responses={status.HTTP_409_CONFLICT: {"description": "Paiement impossible"}},
)
def pay_merchant_participation(
    participation_id: int, user: CurrentUser, session: SessionDep, stripe: StripeDep
) -> CheckoutOut:
    """Ouvre une page de paiement Stripe pour les frais d'inscription."""
    participation, status_name, _, _ = _lock_participation(
        session, participation_id, user
    )
    require_active(status_name)
    return pay(session, stripe, user, participation, status_name)


@router.post(
    "/merchant-participations/{participation_id}/refuse",
    responses={status.HTTP_409_CONFLICT: {"description": "Inscription inactive"}},
)
def refuse_merchant_participation(
    participation_id: int,
    body: RefusalIn,
    user: CurrentUser,
    session: SessionDep,
    stripe: StripeDep,
) -> MerchantParticipationOut:
    """Refuse l'inscription et rembourse les frais payés (responsables seulement)."""
    participation, status_name, merchant, merchant_type = _lock_participation(
        session, participation_id
    )
    refuse(session, stripe, user, participation, status_name, body.reason)
    return merchant_participation_out(
        participation, RegistrationStatusName.REFUSED, merchant, merchant_type
    )
