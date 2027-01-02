"""Historique des paiements et webhook Stripe."""

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ventes_de_garage_api.auth import CurrentUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.models import (
    Payment,
    PaymentStatus,
    PaymentStatusName,
    Refund,
    StripeEvent,
)
from ventes_de_garage_api.orders import close_order_payment, confirm_order_payment
from ventes_de_garage_api.registration_payments import (
    close_registration_payment,
    confirm_registration_payment,
)
from ventes_de_garage_api.routes.seller_account import update_seller_account
from ventes_de_garage_api.stripe_gateway import StripeDep, StripeGateway

router = APIRouter(tags=["paiements"])


class PaymentOut(BaseModel):
    id: int
    participation_id: int | None
    merchant_participation_id: int | None
    order_id: int | None
    status: str
    # Montants en cents, taxes comprises.
    amount: int
    refunded_amount: int
    currency: str
    date_creation: datetime
    date_paid: datetime | None


@router.get("/users/me/payments")
def list_my_payments(user: CurrentUser, session: SessionDep) -> list[PaymentOut]:
    refunded = (
        select(func.coalesce(func.sum(Refund.amount), 0))
        .where(Refund.payment_id == Payment.id)
        .scalar_subquery()
    )
    rows = session.execute(
        select(Payment, PaymentStatus.name, refunded)
        .join(PaymentStatus, Payment.payment_status_id == PaymentStatus.id)
        .where(Payment.user_id == user.id)
        .order_by(Payment.id.desc())
    )
    return [
        PaymentOut(
            id=payment.id,
            participation_id=payment.participation_id,
            merchant_participation_id=payment.merchant_participation_id,
            order_id=payment.order_id,
            status=status_name,
            amount=payment.amount,
            refunded_amount=refunded_amount,
            currency=payment.currency,
            date_creation=payment.date_creation,
            date_paid=payment.date_paid,
        )
        for payment, status_name, refunded_amount in rows
    ]


async def _read_body(request: Request) -> bytes:
    # Seule partie asynchrone : la route reste synchrone, comme toutes les autres.
    return await request.body()


@router.post("/stripe/webhook", status_code=status.HTTP_204_NO_CONTENT)
def receive_stripe_event(
    payload: Annotated[bytes, Depends(_read_body)],
    signature: Annotated[str, Header(alias="Stripe-Signature")],
    stripe: StripeDep,
    session: SessionDep,
) -> None:
    """Reçoit les événements de Stripe, qui peut envoyer le même plusieurs fois.

    Une erreur annule le traitement : Stripe renvoie alors l'événement plus tard.
    """
    content = stripe.read_event(payload, signature)
    event = _lock_event(session, content)
    if event.date_processed is not None:
        return
    _process(session, stripe, content["type"], content["data"]["object"])
    event.date_processed = datetime.now(UTC)
    session.commit()


def _lock_event(session: Session, content: dict[str, Any]) -> StripeEvent:
    """Ajoute l'événement au journal et le verrouille."""
    query = select(StripeEvent).where(StripeEvent.id == content["id"]).with_for_update()
    event = session.scalar(query)
    if event is None:
        session.add(
            StripeEvent(
                id=content["id"],
                type=content["type"],
                payload=content,
                date_received=datetime.now(UTC),
            )
        )
        try:
            # Enregistré tout de suite : il reste une trace si le traitement échoue.
            session.commit()
        except IntegrityError:
            # Le même événement est arrivé deux fois en même temps.
            session.rollback()
        event = session.scalars(query.execution_options(populate_existing=True)).one()
    return event


def _process(
    session: Session, stripe: StripeGateway, event_type: str, content: dict[str, Any]
) -> None:
    if event_type == "account.updated":
        update_seller_account(session, stripe, content["id"])
        return
    if not event_type.startswith("checkout.session."):
        return
    payment_id = (content.get("metadata") or {}).get("payment_id")
    if payment_id is None:
        # Session créée ailleurs que dans cette application.
        return
    payment = session.get_one(Payment, int(payment_id))
    if payment.order_id is not None:
        confirm, close = confirm_order_payment, close_order_payment
    else:
        confirm, close = confirm_registration_payment, close_registration_payment
    match event_type:
        case "checkout.session.completed" | "checkout.session.async_payment_succeeded":
            if content["payment_status"] == "paid":
                confirm(session, stripe, payment, content)
        case "checkout.session.expired":
            close(session, payment, PaymentStatusName.EXPIRED)
        case "checkout.session.async_payment_failed":
            close(session, payment, PaymentStatusName.FAILED)
