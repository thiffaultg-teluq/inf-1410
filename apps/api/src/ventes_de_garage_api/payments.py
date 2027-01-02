"""Opérations communes à tous les paiements."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ventes_de_garage_api.models import (
    Payment,
    PaymentStatus,
    PaymentStatusName,
    Refund,
    SellerOrder,
    User,
)
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.stripe_gateway import StripeGateway

# Stripe exige au moins 30 minutes; la marge couvre le délai de la requête.
CHECKOUT_DURATION = timedelta(minutes=35)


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
    seller_order: SellerOrder | None = None,
    amount: int | None = None,
) -> None:
    """Rembourse un montant ou, par défaut, tout ce qui ne l'a pas encore été.

    Avec seller_order, reprend aussi l'argent déjà versé à ce vendeur.
    """
    if payment.stripe_payment_intent_id is None:
        raise RuntimeError(f"Le paiement {payment.id} n'a pas été encaissé.")
    already_refunded = (
        session.scalar(
            select(func.sum(Refund.amount)).where(Refund.payment_id == payment.id)
        )
        or 0
    )
    if amount is None:
        amount = payment.amount - already_refunded
    # Clé identique si on recommence après une erreur : jamais deux remboursements.
    key = (
        f"payment-{payment.id}-refund"
        if seller_order is None
        else f"seller-order-{seller_order.id}-refund"
    )
    reversal_id = None
    if seller_order is not None and seller_order.stripe_transfer_id is not None:
        # En premier : si le vendeur n'a plus les fonds, rien n'est remboursé.
        reversal_id = stripe.reverse_transfer(
            seller_order.stripe_transfer_id, seller_order.payout_amount, f"{key}-seller"
        )
    if amount > 0:
        session.add(
            Refund(
                payment_id=payment.id,
                seller_order_id=seller_order.id if seller_order else None,
                amount=amount,
                reason=reason,
                stripe_refund_id=stripe.refund(
                    payment.stripe_payment_intent_id, amount, key
                ),
                stripe_transfer_reversal_id=reversal_id,
                requested_by_user_id=requested_by_user_id,
                date_creation=datetime.now(UTC),
            )
        )
    total_refunded = already_refunded + amount
    if total_refunded > 0:
        set_payment_status(
            session,
            payment,
            PaymentStatusName.REFUNDED
            if total_refunded == payment.amount
            else PaymentStatusName.PARTIALLY_REFUNDED,
        )
