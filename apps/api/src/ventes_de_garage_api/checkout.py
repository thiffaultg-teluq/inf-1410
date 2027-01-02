"""Création des commandes : passage à la caisse et ventes sur place."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from ventes_de_garage_core.taxes import add_taxes, percentage_fee

from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.models import (
    CartItem,
    GarageSale,
    Item,
    ItemParticipation,
    ItemStatus,
    ItemStatusName,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusName,
    Participation,
    Payment,
    PaymentStatus,
    PaymentStatusName,
    SaleMode,
    SellerOrder,
    SellerOrderStatus,
    SellerOrderStatusName,
    User,
)
from ventes_de_garage_api.orders import cancel_unpaid_order, lock_order
from ventes_de_garage_api.payments import CHECKOUT_DURATION
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.routes.cart import lock_cart, purchasable_item_ids
from ventes_de_garage_api.routes.items import offered_participations
from ventes_de_garage_api.stripe_gateway import (
    CURRENCY,
    Checkout,
    CheckoutLine,
    StripeGateway,
)

# Limites de Stripe : 0,50 $ par paiement, et 100 lignes, dont les frais et les taxes.
MINIMUM_TOTAL = 50
MAXIMUM_ITEMS = 97


def checkout_cart(
    session: Session, stripe: StripeGateway, user: User
) -> tuple[Payment, Checkout]:
    """Transforme le panier en commande, réserve les items et ouvre le paiement."""
    _cancel_pending_orders(session, stripe, user)

    cart = lock_cart(session, user)
    item_ids = session.scalars(
        select(CartItem.item_id).where(CartItem.cart_id == cart.id)
    ).all()
    if not item_ids:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Votre panier est vide.")
    if len(item_ids) > MAXIMUM_ITEMS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Une commande contient au plus {MAXIMUM_ITEMS} items.",
        )

    # Partagé entre acheteurs, mais empêche de fermer une inscription entre-temps.
    locked = set(
        session.scalars(
            select(Participation.id)
            .where(Participation.id.in_(_pickup_places(session, item_ids).values()))
            .order_by(Participation.id)
            .with_for_update(read=True)
        )
    )
    items = _lock_items(session, item_ids)
    # Relu après les verrous : plus rien ne peut changer.
    purchasable = set(
        session.scalars(purchasable_item_ids().where(Item.id.in_(item_ids)))
    )
    pickup_places = _pickup_places(session, item_ids)
    unavailable = [
        item.title
        for item in items
        if item.id not in purchasable or pickup_places.get(item.id) not in locked
    ]
    if unavailable:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Ces items ne sont plus disponibles : {', '.join(unavailable)}.",
        )

    settings = get_settings()
    subtotal = sum(item.price for item in items)
    fees = add_taxes(percentage_fee(subtotal, settings.service_fee_percent))
    total = subtotal + fees.total
    if total < MINIMUM_TOTAL:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Le total doit être d'au moins 0,50 $ pour payer en ligne.",
        )
    now = datetime.now(UTC)
    order = Order(
        buyer_user_id=user.id,
        order_status_id=reference_id(session, OrderStatus, OrderStatusName.PENDING),
        channel=SaleMode.ONLINE,
        subtotal=subtotal,
        service_fee=fees.subtotal,
        gst=fees.gst,
        qst=fees.qst,
        total=total,
        currency=CURRENCY,
        date_creation=now,
    )
    session.add(order)
    session.flush()

    groups: dict[tuple[int, int], list[Item]] = defaultdict(list)
    for item in items:
        groups[item.user_id, pickup_places[item.id]].append(item)
    for (seller_id, participation_id), group in groups.items():
        part = sum(item.price for item in group)
        commission = percentage_fee(part, settings.commission_percent)
        _add_seller_order(
            session,
            SellerOrder(
                order_id=order.id,
                seller_user_id=seller_id,
                pickup_participation_id=participation_id,
                seller_order_status_id=reference_id(
                    session, SellerOrderStatus, SellerOrderStatusName.TO_PREPARE
                ),
                subtotal=part,
                application_fee=commission,
                payout_amount=part - commission,
            ),
            {item: item.price for item in group},
        )
    reserved_id = reference_id(session, ItemStatus, ItemStatusName.RESERVED)
    for item in items:
        item.item_status_id = reserved_id

    payment = Payment(
        user_id=user.id,
        order_id=order.id,
        payment_status_id=reference_id(
            session, PaymentStatus, PaymentStatusName.PENDING
        ),
        amount=total,
        currency=CURRENCY,
        date_creation=now,
    )
    session.add(payment)
    session.flush()
    checkout = stripe.create_checkout(
        user,
        payment.id,
        [
            *(CheckoutLine(item.title, item.price) for item in items),
            CheckoutLine("Frais de service", fees.subtotal),
            CheckoutLine("TPS", fees.gst),
            CheckoutLine("TVQ", fees.qst),
        ],
        int((now + CHECKOUT_DURATION).timestamp()),
    )
    payment.stripe_checkout_session_id = checkout.session_id
    session.commit()
    return payment, checkout


def record_in_person_sale(
    session: Session, participation: Participation, prices: dict[int, int]
) -> SellerOrder:
    """Enregistre des items vendus sur place, sans frais, au prix convenu."""
    items = _lock_items(session, list(prices))
    available = set(
        session.scalars(
            select(Item.id)
            .join(ItemStatus, Item.item_status_id == ItemStatus.id)
            .join(ItemParticipation, ItemParticipation.item_id == Item.id)
            .where(
                Item.id.in_(prices),
                Item.user_id == participation.user_id,
                ItemStatus.name == ItemStatusName.AVAILABLE,
                ItemParticipation.participation_id == participation.id,
            )
        )
    )
    missing = sorted(set(prices) - available)
    if missing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Ces items ne sont pas disponibles à cette vente : "
            f"{', '.join(map(str, missing))}.",
        )
    total = sum(prices.values())
    now = datetime.now(UTC)
    order = Order(
        order_status_id=reference_id(session, OrderStatus, OrderStatusName.PAID),
        channel=SaleMode.IN_PERSON,
        subtotal=total,
        service_fee=0,
        gst=0,
        qst=0,
        total=total,
        currency=CURRENCY,
        date_creation=now,
        date_paid=now,
    )
    session.add(order)
    session.flush()
    seller_order = SellerOrder(
        order_id=order.id,
        seller_user_id=participation.user_id,
        pickup_participation_id=participation.id,
        seller_order_status_id=reference_id(
            session, SellerOrderStatus, SellerOrderStatusName.PICKED_UP
        ),
        subtotal=total,
        application_fee=0,
        payout_amount=total,
        date_picked_up=now,
    )
    _add_seller_order(session, seller_order, {item: prices[item.id] for item in items})
    sold_id = reference_id(session, ItemStatus, ItemStatusName.SOLD)
    for item in items:
        item.item_status_id = sold_id
    session.commit()
    return seller_order


def _cancel_pending_orders(session: Session, stripe: StripeGateway, user: User) -> None:
    """Libère les items d'un passage à la caisse abandonné."""
    order_ids = session.scalars(
        select(Order.id)
        .join(OrderStatus, Order.order_status_id == OrderStatus.id)
        .where(
            Order.buyer_user_id == user.id, OrderStatus.name == OrderStatusName.PENDING
        )
        .order_by(Order.id)
    ).all()
    for order_id in order_ids:
        order, order_status = lock_order(session, order_id)
        if order_status == OrderStatusName.PENDING and not cancel_unpaid_order(
            session, stripe, order
        ):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail="Votre paiement est reçu et sera confirmé dans quelques "
                "instants.",
            )
        # Libère les verrous avant de prendre celui du panier (voir orders.py).
        session.commit()


def _pickup_places(session: Session, item_ids: Sequence[int]) -> dict[int, int]:
    """Inscription où récupérer chaque item : la première vente où il est offert."""
    places: dict[int, int] = {}
    for item_id, participation_id in session.execute(
        offered_participations()
        .where(ItemParticipation.item_id.in_(item_ids))
        .order_by(GarageSale.date_start, Participation.id)
    ):
        places.setdefault(item_id, participation_id)
    return places


def _lock_items(session: Session, item_ids: Sequence[int]) -> Sequence[Item]:
    return session.scalars(
        select(Item)
        .where(Item.id.in_(item_ids))
        .order_by(Item.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()


def _add_seller_order(
    session: Session, seller_order: SellerOrder, prices: dict[Item, int]
) -> None:
    session.add(seller_order)
    session.flush()
    session.add_all(
        OrderItem(
            seller_order_id=seller_order.id,
            item_id=item.id,
            title=item.title,
            unit_price=price,
            is_active=True,
        )
        for item, price in prices.items()
    )
