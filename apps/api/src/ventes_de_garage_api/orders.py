"""Vie d'une commande après sa création : paiement, récupération, remboursement.

Ordre des verrous, toujours le même pour éviter les interblocages :
panier, inscription, commande, paiement, items.
"""

from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ventes_de_garage_api.models import (
    Cart,
    CartItem,
    Item,
    ItemStatus,
    ItemStatusName,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusName,
    Participation,
    Payment,
    PaymentStatusName,
    SaleMode,
    SellerAccount,
    SellerOrder,
    SellerOrderStatus,
    SellerOrderStatusName,
    User,
)
from ventes_de_garage_api.payments import (
    record_collected,
    refund_payment,
    set_payment_status,
)
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.stripe_gateway import StripeGateway

# Parties de commande que l'acheteur n'a pas encore récupérées.
AWAITING_PICKUP = (SellerOrderStatusName.TO_PREPARE, SellerOrderStatusName.READY)
# Parties de commande qui ne comptent plus.
CLOSED = (SellerOrderStatusName.CANCELLED, SellerOrderStatusName.REFUNDED)


def lock_order(session: Session, order_id: int) -> tuple[Order, OrderStatusName]:
    order = session.scalars(
        select(Order)
        .where(Order.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    name = session.get_one(OrderStatus, order.order_status_id).name
    return order, OrderStatusName(name)


def lock_seller_order(
    session: Session, seller_order_id: int
) -> tuple[Order, SellerOrder, SellerOrderStatusName]:
    """Verrouille toute la commande, puis relit la partie du vendeur."""
    seller_order = session.get(SellerOrder, seller_order_id)
    if seller_order is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cette commande n'existe pas."
        )
    order, _ = lock_order(session, seller_order.order_id)
    session.refresh(seller_order)
    return order, seller_order, get_seller_order_status(session, seller_order)


def get_seller_order_status(
    session: Session, seller_order: SellerOrder
) -> SellerOrderStatusName:
    name = session.get_one(SellerOrderStatus, seller_order.seller_order_status_id).name
    return SellerOrderStatusName(name)


def set_seller_order_status(
    session: Session, seller_order: SellerOrder, name: SellerOrderStatusName
) -> None:
    seller_order.seller_order_status_id = reference_id(session, SellerOrderStatus, name)


def _set_order_status(session: Session, order: Order, name: OrderStatusName) -> None:
    order.order_status_id = reference_id(session, OrderStatus, name)


def _lock_payment(session: Session, order: Order) -> Payment | None:
    """Une vente sur place n'a pas de paiement."""
    return session.scalar(
        select(Payment)
        .where(Payment.order_id == order.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def _set_items_status(
    session: Session, seller_order_ids: list[int], name: ItemStatusName
) -> None:
    """Change le statut des items, verrouillés dans un ordre fixe."""
    items = session.scalars(
        select(Item)
        .join(OrderItem, OrderItem.item_id == Item.id)
        .where(OrderItem.seller_order_id.in_(seller_order_ids))
        .order_by(Item.id)
        .with_for_update(of=Item)
        .execution_options(populate_existing=True)
    ).all()
    status_id = reference_id(session, ItemStatus, name)
    for item in items:
        item.item_status_id = status_id


def _deactivate_items(session: Session, seller_order_ids: list[int]) -> None:
    session.execute(
        update(OrderItem)
        .where(OrderItem.seller_order_id.in_(seller_order_ids))
        .values(is_active=False)
    )


def _release_order(
    session: Session, order: Order, order_status: OrderStatusName
) -> None:
    """Ferme une commande impayée et remet ses items en vente."""
    seller_orders = session.scalars(
        select(SellerOrder).where(SellerOrder.order_id == order.id)
    ).all()
    for seller_order in seller_orders:
        set_seller_order_status(session, seller_order, SellerOrderStatusName.CANCELLED)
    ids = [seller_order.id for seller_order in seller_orders]
    _set_items_status(session, ids, ItemStatusName.AVAILABLE)
    _deactivate_items(session, ids)
    _set_order_status(session, order, order_status)


def cancel_unpaid_order(session: Session, stripe: StripeGateway, order: Order) -> bool:
    """Annule une commande verrouillée et impayée. Faux si elle vient d'être payée."""
    payment = _lock_payment(session, order)
    if payment is not None:
        if payment.stripe_checkout_session_id and not stripe.close_checkout(
            payment.stripe_checkout_session_id
        ):
            return False
        set_payment_status(session, payment, PaymentStatusName.EXPIRED)
    _release_order(session, order, OrderStatusName.CANCELLED)
    return True


def confirm_order_payment(
    session: Session, stripe: StripeGateway, payment: Payment, checkout: dict[str, Any]
) -> None:
    """Enregistre un paiement encaissé : les items sont vendus."""
    order, order_status = _lock_order_of(session, payment)
    session.refresh(payment, with_for_update=True)
    if payment.date_paid is not None:
        return
    if checkout["amount_total"] != payment.amount:
        raise RuntimeError(f"Montant inattendu pour le paiement {payment.id}.")
    record_collected(
        session, payment, checkout["payment_intent"], checkout.get("customer")
    )
    if order_status != OrderStatusName.PENDING:
        # Annulée ou expirée entre-temps : les items sont peut-être déjà revendus.
        refund_payment(
            session,
            stripe,
            payment,
            reason=f"Commande déjà {order_status} au moment du paiement",
            requested_by_user_id=payment.user_id,
        )
        return
    set_payment_status(session, payment, PaymentStatusName.PAID)
    _set_order_status(session, order, OrderStatusName.PAID)
    order.date_paid = payment.date_paid
    seller_order_ids = list(
        session.scalars(select(SellerOrder.id).where(SellerOrder.order_id == order.id))
    )
    _set_items_status(session, seller_order_ids, ItemStatusName.SOLD)
    # Retire du panier ce qui vient d'être acheté.
    session.execute(
        delete(CartItem).where(
            CartItem.cart_id.in_(
                select(Cart.id).where(Cart.user_id == payment.user_id)
            ),
            CartItem.item_id.in_(
                select(OrderItem.item_id).where(
                    OrderItem.seller_order_id.in_(seller_order_ids)
                )
            ),
        )
    )


def close_order_payment(
    session: Session, payment: Payment, new_status: PaymentStatusName
) -> None:
    """Paiement expiré ou échoué : la commande expire, sauf si elle est payée."""
    order, order_status = _lock_order_of(session, payment)
    session.refresh(payment, with_for_update=True)
    if payment.date_paid is not None:
        return
    set_payment_status(session, payment, new_status)
    if order_status == OrderStatusName.PENDING:
        _release_order(session, order, OrderStatusName.EXPIRED)


def _lock_order_of(session: Session, payment: Payment) -> tuple[Order, OrderStatusName]:
    if payment.order_id is None:
        raise RuntimeError(f"Le paiement {payment.id} n'est lié à aucune commande.")
    return lock_order(session, payment.order_id)


def confirm_pickup(
    session: Session, stripe: StripeGateway, order: Order, seller_order: SellerOrder
) -> None:
    """Note la récupération et verse sa part au vendeur. Commande déjà verrouillée."""
    payment = _lock_payment(session, order)
    if payment is not None and seller_order.payout_amount > 0:
        if payment.stripe_payment_intent_id is None:
            raise RuntimeError(f"Le paiement {payment.id} n'a pas été encaissé.")
        account = session.get_one(SellerAccount, seller_order.seller_user_id)
        seller_order.stripe_transfer_id = stripe.transfer(
            payment.stripe_payment_intent_id,
            account.stripe_account_id,
            seller_order.payout_amount,
            f"seller-order-{seller_order.id}-transfer",
        )
    seller_order.date_picked_up = datetime.now(UTC)
    set_seller_order_status(session, seller_order, SellerOrderStatusName.PICKED_UP)


def refund_seller_order(
    session: Session,
    stripe: StripeGateway,
    order: Order,
    seller_order: SellerOrder,
    *,
    reason: str,
    requested_by: User,
) -> None:
    """Annule la partie d'un vendeur et rembourse l'acheteur. Commande verrouillée.

    Les frais de service sont remboursés avec la dernière partie, donc seulement si
    toute la commande est remboursée.
    """
    other_open_parts = session.scalars(
        select(SellerOrder.id)
        .join(
            SellerOrderStatus,
            SellerOrder.seller_order_status_id == SellerOrderStatus.id,
        )
        .where(
            SellerOrder.order_id == order.id,
            SellerOrder.id != seller_order.id,
            SellerOrderStatus.name.not_in(CLOSED),
        )
    ).all()
    in_person = order.channel == SaleMode.IN_PERSON
    was_picked_up = seller_order.date_picked_up is not None
    payment = _lock_payment(session, order)
    if payment is not None:
        refund_payment(
            session,
            stripe,
            payment,
            reason=reason,
            requested_by_user_id=requested_by.id,
            seller_order=seller_order,
            amount=seller_order.subtotal if other_open_parts else None,
        )
    set_seller_order_status(
        session,
        seller_order,
        SellerOrderStatusName.CANCELLED
        if in_person
        else SellerOrderStatusName.REFUNDED,
    )
    if in_person or not was_picked_up:
        _set_items_status(session, [seller_order.id], ItemStatusName.AVAILABLE)
    _deactivate_items(session, [seller_order.id])
    if not other_open_parts:
        _set_order_status(
            session,
            order,
            OrderStatusName.CANCELLED if in_person else OrderStatusName.REFUNDED,
        )
    # Visible par les requêtes suivantes, même avant la fin de la transaction.
    session.flush()


def cancel_participation_orders(
    session: Session,
    stripe: StripeGateway,
    participation: Participation,
    *,
    reason: str,
    requested_by: User,
) -> None:
    """Rembourse ce qui devait être récupéré à une inscription qui ferme.

    L'inscription doit être verrouillée : aucune commande ne peut s'y ajouter.
    """
    seller_order_ids = session.scalars(
        select(SellerOrder.id)
        .join(
            SellerOrderStatus,
            SellerOrder.seller_order_status_id == SellerOrderStatus.id,
        )
        .where(
            SellerOrder.pickup_participation_id == participation.id,
            SellerOrderStatus.name.in_(AWAITING_PICKUP),
        )
        .order_by(SellerOrder.order_id, SellerOrder.id)
    ).all()
    for seller_order_id in seller_order_ids:
        order, seller_order, seller_order_status = lock_seller_order(
            session, seller_order_id
        )
        if seller_order_status not in AWAITING_PICKUP:
            continue
        if order.date_paid is not None:
            refund_seller_order(
                session,
                stripe,
                order,
                seller_order,
                reason=reason,
                requested_by=requested_by,
            )
        elif not cancel_unpaid_order(session, stripe, order):
            # Payée à l'instant : le webhook remboursera (voir confirm_order_payment).
            _release_order(session, order, OrderStatusName.CANCELLED)
        session.flush()
