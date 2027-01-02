"""Opérations communes à tous les paiements."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ventes_de_garage_api.models import (
    Payment,
    PaymentStatus,
    PaymentStatusName,
    Refund,
    User,
)
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.stripe_gateway import StripeGateway


def set_payment_status(
    session: Session, payment: Payment, name: PaymentStatusName
) -> None:
    payment.payment_status_id = reference_id(session, PaymentStatus, name)


def record_collected(
    session: Session, payment: Payment, payment_intent_id: str, customer_id: str | None
) -> None:
    """Note l'encaissement et le client Stripe, pour le réutiliser la prochaine fois."""
    payment.date_paid = datetime.now(UTC)
    payment.stripe_payment_intent_id = payment_intent_id
    user = session.get_one(User, payment.user_id)
    if user.stripe_customer_id is None:
        user.stripe_customer_id = customer_id


def refund_payment(
    session: Session,
    stripe: StripeGateway,
    payment: Payment,
    *,
    reason: str,
    requested_by_user_id: int,
) -> None:
    """Rembourse tout ce qui ne l'a pas encore été."""
    if payment.stripe_payment_intent_id is None:
        raise RuntimeError(f"Le paiement {payment.id} n'a pas été encaissé.")
    already_refunded = (
        session.scalar(
            select(func.sum(Refund.amount)).where(Refund.payment_id == payment.id)
        )
        or 0
    )
    amount = payment.amount - already_refunded
    stripe_refund_id = stripe.refund(
        payment.stripe_payment_intent_id,
        amount,
        # Identique si on recommence après une erreur, différente pour la suite.
        idempotency_key=f"payment-{payment.id}-refund-{already_refunded}",
    )
    session.add(
        Refund(
            payment_id=payment.id,
            amount=amount,
            reason=reason,
            stripe_refund_id=stripe_refund_id,
            requested_by_user_id=requested_by_user_id,
            date_creation=datetime.now(UTC),
        )
    )
    set_payment_status(session, payment, PaymentStatusName.REFUNDED)
