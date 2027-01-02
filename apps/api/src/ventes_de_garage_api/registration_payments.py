"""Paiement et remboursement des frais d'inscription (vendeurs et marchands).

Ordre des verrous, toujours le même pour éviter les interblocages :
l'inscription d'abord, le paiement ensuite.
"""

from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from ventes_de_garage_api.models import (
    GarageSale,
    MerchantParticipation,
    MerchantParticipationStatus,
    Participation,
    ParticipationStatus,
    Payment,
    PaymentStatus,
    PaymentStatusName,
    RegistrationStatusName,
    User,
)
from ventes_de_garage_api.orders import cancel_participation_orders
from ventes_de_garage_api.payments import (
    CHECKOUT_DURATION,
    record_collected,
    refund_payment,
    set_payment_status,
)
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.stripe_gateway import (
    CURRENCY,
    Checkout,
    CheckoutLine,
    StripeGateway,
)

type Registration = Participation | MerchantParticipation

ACTIVE_STATUSES = (RegistrationStatusName.PENDING, RegistrationStatusName.APPROVED)


def get_registration_status(
    session: Session, registration: Registration
) -> RegistrationStatusName:
    if isinstance(registration, Participation):
        name = session.get_one(
            ParticipationStatus, registration.participation_status_id
        ).name
    else:
        name = session.get_one(
            MerchantParticipationStatus, registration.merchant_participation_status_id
        ).name
    return RegistrationStatusName(name)


def set_registration_status(
    session: Session, registration: Registration, name: RegistrationStatusName
) -> None:
    if isinstance(registration, Participation):
        registration.participation_status_id = reference_id(
            session, ParticipationStatus, name
        )
    else:
        registration.merchant_participation_status_id = reference_id(
            session, MerchantParticipationStatus, name
        )


def start_checkout(
    session: Session, stripe: StripeGateway, user: User, registration: Registration
) -> tuple[Payment, Checkout]:
    """Ouvre une page de paiement. L'inscription doit déjà être verrouillée."""
    if not _close_pending_checkout(session, stripe, registration):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Votre paiement est reçu et sera confirmé dans quelques instants.",
        )
    sale = session.get_one(GarageSale, registration.garage_sale_id)
    now = datetime.now(UTC)
    payment = Payment(
        user_id=user.id,
        payment_status_id=reference_id(
            session, PaymentStatus, PaymentStatusName.PENDING
        ),
        amount=registration.fee_total,
        currency=CURRENCY,
        date_creation=now,
    )
    if isinstance(registration, Participation):
        payment.participation_id = registration.id
    else:
        payment.merchant_participation_id = registration.id
    session.add(payment)
    session.flush()
    checkout = stripe.create_checkout(
        user,
        payment.id,
        [
            CheckoutLine(f"Inscription : {sale.title}", registration.fee_subtotal),
            CheckoutLine("TPS", registration.fee_gst),
            CheckoutLine("TVQ", registration.fee_qst),
        ],
        int((now + CHECKOUT_DURATION).timestamp()),
    )
    payment.stripe_checkout_session_id = checkout.session_id
    session.commit()
    return payment, checkout


def close_registration(
    session: Session,
    stripe: StripeGateway,
    registration: Registration,
    new_status: RegistrationStatusName,
    *,
    reason: str,
    requested_by: User,
) -> None:
    """Refuse ou annule une inscription verrouillée, et rembourse ce qui est payé.

    Les commandes qui devaient être récupérées chez ce vendeur sont remboursées aussi.
    """
    # Si Stripe vient d'encaisser, le webhook trouvera l'inscription fermée et
    # remboursera lui-même (voir confirm_registration_payment).
    _close_pending_checkout(session, stripe, registration)
    if isinstance(registration, Participation):
        cancel_participation_orders(
            session, stripe, registration, reason=reason, requested_by=requested_by
        )
    payment = session.scalar(
        select(Payment)
        .join(PaymentStatus, Payment.payment_status_id == PaymentStatus.id)
        .where(_pays_for(registration), PaymentStatus.name == PaymentStatusName.PAID)
        .with_for_update(of=Payment)
    )
    if payment is not None:
        refund_payment(
            session,
            stripe,
            payment,
            reason=reason,
            requested_by_user_id=requested_by.id,
        )
    set_registration_status(session, registration, new_status)
    session.commit()


def cancel_sale_registrations(
    session: Session, stripe: StripeGateway, sale: GarageSale, requested_by: User
) -> None:
    """Annule et rembourse toutes les inscriptions actives d'une vente annulée.

    Chaque inscription est enregistrée séparément : si Stripe échoue en cours de
    route, relancer l'annulation reprend là où elle s'est arrêtée.
    """
    participation_ids = session.scalars(
        select(Participation.id)
        .join(
            ParticipationStatus,
            Participation.participation_status_id == ParticipationStatus.id,
        )
        .where(
            Participation.garage_sale_id == sale.id,
            ParticipationStatus.name.in_(ACTIVE_STATUSES),
        )
        .order_by(Participation.id)
    ).all()
    merchant_participation_ids = session.scalars(
        select(MerchantParticipation.id)
        .join(
            MerchantParticipationStatus,
            MerchantParticipation.merchant_participation_status_id
            == MerchantParticipationStatus.id,
        )
        .where(
            MerchantParticipation.garage_sale_id == sale.id,
            MerchantParticipationStatus.name.in_(ACTIVE_STATUSES),
        )
        .order_by(MerchantParticipation.id)
    ).all()
    targets: list[tuple[type[Registration], int]] = [
        *((Participation, id_) for id_ in participation_ids),
        *((MerchantParticipation, id_) for id_ in merchant_participation_ids),
    ]
    for table, registration_id in targets:
        registration = _lock(session, table, registration_id)
        if get_registration_status(session, registration) in ACTIVE_STATUSES:
            close_registration(
                session,
                stripe,
                registration,
                RegistrationStatusName.CANCELLED,
                reason="Vente de garage annulée",
                requested_by=requested_by,
            )


def confirm_registration_payment(
    session: Session, stripe: StripeGateway, payment: Payment, checkout: dict[str, Any]
) -> None:
    """Enregistre un paiement encaissé et approuve l'inscription."""
    registration = _lock_registration_of(session, payment)
    session.refresh(payment, with_for_update=True)
    if payment.date_paid is not None:
        return
    if checkout["amount_total"] != payment.amount:
        raise RuntimeError(f"Montant inattendu pour le paiement {payment.id}.")
    record_collected(
        session, payment, checkout["payment_intent"], checkout.get("customer")
    )
    registration_status = get_registration_status(session, registration)
    if registration_status == RegistrationStatusName.PENDING:
        set_payment_status(session, payment, PaymentStatusName.PAID)
        set_registration_status(session, registration, RegistrationStatusName.APPROVED)
    else:
        # Annulée, refusée ou déjà payée pendant que l'utilisateur payait.
        refund_payment(
            session,
            stripe,
            payment,
            reason=f"Inscription déjà {registration_status} au moment du paiement",
            requested_by_user_id=payment.user_id,
        )


def close_registration_payment(
    session: Session, payment: Payment, new_status: PaymentStatusName
) -> None:
    """Marque un paiement expiré ou échoué, sauf s'il a été encaissé."""
    _lock_registration_of(session, payment)
    session.refresh(payment, with_for_update=True)
    if payment.date_paid is None:
        set_payment_status(session, payment, new_status)


def _pays_for(registration: Registration) -> ColumnElement[bool]:
    if isinstance(registration, Participation):
        return Payment.participation_id == registration.id
    return Payment.merchant_participation_id == registration.id


def _close_pending_checkout(
    session: Session, stripe: StripeGateway, registration: Registration
) -> bool:
    """Ferme la page de paiement encore ouverte. Faux si elle vient d'être payée."""
    pending = session.scalars(
        select(Payment)
        .join(PaymentStatus, Payment.payment_status_id == PaymentStatus.id)
        .where(_pays_for(registration), PaymentStatus.name == PaymentStatusName.PENDING)
        .with_for_update(of=Payment)
    ).all()
    for payment in pending:
        if payment.stripe_checkout_session_id and not stripe.close_checkout(
            payment.stripe_checkout_session_id
        ):
            return False
        set_payment_status(session, payment, PaymentStatusName.EXPIRED)
    return True


def _lock_registration_of(session: Session, payment: Payment) -> Registration:
    if payment.participation_id is not None:
        return _lock(session, Participation, payment.participation_id)
    if payment.merchant_participation_id is not None:
        return _lock(session, MerchantParticipation, payment.merchant_participation_id)
    raise RuntimeError(f"Le paiement {payment.id} n'est lié à aucune inscription.")


def _lock[T: Participation | MerchantParticipation](
    session: Session, table: type[T], registration_id: int
) -> T:
    return session.scalars(
        select(table)
        .where(table.id == registration_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
