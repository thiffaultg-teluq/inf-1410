"""Commandes : achats, ventes, récupération et remboursement."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime, time
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ventes_de_garage_api.auth import CurrentUser
from ventes_de_garage_api.checkout import checkout_cart, record_in_person_sale
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.fields import Cents
from ventes_de_garage_api.models import (
    GarageSale,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusName,
    Participation,
    ParticipationStatus,
    RegistrationStatusName,
    SaleMode,
    SellerOrder,
    SellerOrderStatus,
    SellerOrderStatusName,
    User,
)
from ventes_de_garage_api.orders import (
    AWAITING_PICKUP,
    CLOSED,
    cancel_unpaid_order,
    confirm_pickup,
    lock_order,
    lock_seller_order,
    refund_seller_order,
    set_seller_order_status,
)
from ventes_de_garage_api.permissions import PermissionCode, has_permission
from ventes_de_garage_api.registrations import CheckoutOut, RefusalIn
from ventes_de_garage_api.stripe_gateway import StripeDep

router = APIRouter(tags=["commandes"])


class InPersonItemIn(BaseModel):
    item_id: int
    # Prix convenu sur place, en cents.
    price: Cents


class InPersonSaleIn(BaseModel):
    participation_id: int
    items: Annotated[list[InPersonItemIn], Field(min_length=1, max_length=100)]


class OrderItemOut(BaseModel):
    item_id: int
    title: str
    # En cents.
    unit_price: int


class PickupOut(BaseModel):
    participation_id: int
    garage_sale_id: int
    address: str
    postal_code: str
    hour_opening: time
    hour_closing: time


class SellerOrderOut(BaseModel):
    """Partie d'une commande, telle que vue par l'acheteur."""

    id: int
    order_id: int
    seller_first_name: str
    status: str
    # En cents.
    subtotal: int
    pickup: PickupOut
    items: list[OrderItemOut]
    date_picked_up: datetime | None


class SaleOut(SellerOrderOut):
    """La même partie, telle que vue par le vendeur."""

    channel: str
    # Nul pour une vente sur place.
    buyer_first_name: str | None
    application_fee: int
    payout_amount: int
    date_paid: datetime | None


class OrderOut(BaseModel):
    id: int
    status: str
    # Montants en cents.
    subtotal: int
    service_fee: int
    gst: int
    qst: int
    total: int
    currency: str
    seller_orders: list[SellerOrderOut]
    date_creation: datetime
    date_paid: datetime | None


def _sales_out(session: Session, seller_orders: Sequence[SellerOrder]) -> list[SaleOut]:
    """Ajoute les détails, en une requête par table (pas de N+1)."""
    items: dict[int, list[OrderItemOut]] = defaultdict(list)
    for item in session.scalars(
        select(OrderItem)
        .where(OrderItem.seller_order_id.in_([part.id for part in seller_orders]))
        .order_by(OrderItem.id)
    ):
        items[item.seller_order_id].append(
            OrderItemOut(
                item_id=item.item_id, title=item.title, unit_price=item.unit_price
            )
        )
    statuses = {row.id: row.name for row in session.scalars(select(SellerOrderStatus))}
    orders = {
        order.id: order
        for order in session.scalars(
            select(Order).where(Order.id.in_({part.order_id for part in seller_orders}))
        )
    }
    places = {
        place.id: place
        for place in session.scalars(
            select(Participation).where(
                Participation.id.in_(
                    {part.pickup_participation_id for part in seller_orders}
                )
            )
        )
    }
    user_ids = {part.seller_user_id for part in seller_orders} | {
        order.buyer_user_id for order in orders.values() if order.buyer_user_id
    }
    names = {
        user.id: user.first_name
        for user in session.scalars(select(User).where(User.id.in_(user_ids)))
    }
    result = []
    for part in seller_orders:
        order = orders[part.order_id]
        place = places[part.pickup_participation_id]
        result.append(
            SaleOut(
                id=part.id,
                order_id=part.order_id,
                seller_first_name=names[part.seller_user_id],
                status=statuses[part.seller_order_status_id],
                subtotal=part.subtotal,
                pickup=PickupOut(
                    participation_id=place.id,
                    garage_sale_id=place.garage_sale_id,
                    address=place.address,
                    postal_code=place.postal_code,
                    hour_opening=place.hour_opening,
                    hour_closing=place.hour_closing,
                ),
                items=items[part.id],
                date_picked_up=part.date_picked_up,
                channel=order.channel,
                buyer_first_name=names[order.buyer_user_id]
                if order.buyer_user_id
                else None,
                application_fee=part.application_fee,
                payout_amount=part.payout_amount,
                date_paid=order.date_paid,
            )
        )
    return result


def _orders_out(session: Session, orders: Sequence[Order]) -> list[OrderOut]:
    seller_orders = session.scalars(
        select(SellerOrder)
        .where(SellerOrder.order_id.in_([order.id for order in orders]))
        .order_by(SellerOrder.id)
    ).all()
    parts: dict[int, list[SellerOrderOut]] = defaultdict(list)
    for sale in _sales_out(session, seller_orders):
        # L'acheteur ne voit pas la commission : seuls les champs communs sont copiés.
        parts[sale.order_id].append(
            SellerOrderOut(**sale.model_dump(include=set(SellerOrderOut.model_fields)))
        )
    statuses = {row.id: row.name for row in session.scalars(select(OrderStatus))}
    return [
        OrderOut(
            id=order.id,
            status=statuses[order.order_status_id],
            subtotal=order.subtotal,
            service_fee=order.service_fee,
            gst=order.gst,
            qst=order.qst,
            total=order.total,
            currency=order.currency,
            seller_orders=parts[order.id],
            date_creation=order.date_creation,
            date_paid=order.date_paid,
        )
        for order in orders
    ]


def _require_own_order(session: Session, user: User, order_id: int) -> Order:
    order = session.get(Order, order_id)
    if order is None or order.buyer_user_id != user.id:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cette commande n'existe pas."
        )
    return order


def _is_moderator(session: Session, user: User, seller_order: SellerOrder) -> bool:
    place = session.get_one(Participation, seller_order.pickup_participation_id)
    sale = session.get_one(GarageSale, place.garage_sale_id)
    return has_permission(
        session, user, PermissionCode.MODERATE_PARTICIPATIONS, sale.region_id
    )


def _not_found() -> HTTPException:
    return HTTPException(
        status.HTTP_404_NOT_FOUND, detail="Cette commande n'existe pas."
    )


def _wrong_status(status_name: str) -> HTTPException:
    return HTTPException(
        status.HTTP_409_CONFLICT,
        detail=f"Action impossible : le statut est « {status_name} ».",
    )


@router.post(
    "/cart/checkout",
    responses={status.HTTP_409_CONFLICT: {"description": "Commande impossible"}},
)
def checkout(user: CurrentUser, session: SessionDep, stripe: StripeDep) -> CheckoutOut:
    """Réserve les items du panier et ouvre une page de paiement Stripe.

    Recommencer annule la commande impayée précédente.
    """
    payment, page = checkout_cart(session, stripe, user)
    return CheckoutOut(payment_id=payment.id, url=page.url)


@router.get("/users/me/orders")
def list_my_orders(user: CurrentUser, session: SessionDep) -> list[OrderOut]:
    """Historique d'achats."""
    orders = session.scalars(
        select(Order).where(Order.buyer_user_id == user.id).order_by(Order.id.desc())
    ).all()
    return _orders_out(session, orders)


@router.get("/orders/{order_id}")
def get_order(order_id: int, user: CurrentUser, session: SessionDep) -> OrderOut:
    return _orders_out(session, [_require_own_order(session, user, order_id)])[0]


@router.post(
    "/orders/{order_id}/cancel",
    responses={status.HTTP_409_CONFLICT: {"description": "Commande déjà payée"}},
)
def cancel_order(
    order_id: int, user: CurrentUser, session: SessionDep, stripe: StripeDep
) -> OrderOut:
    """Annule une commande impayée et remet ses items en vente."""
    _require_own_order(session, user, order_id)
    order, order_status = lock_order(session, order_id)
    if order_status != OrderStatusName.PENDING:
        raise _wrong_status(order_status)
    if not cancel_unpaid_order(session, stripe, order):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Cette commande vient d'être payée."
        )
    session.commit()
    return _orders_out(session, [order])[0]


@router.get("/users/me/sales")
def list_my_sales(user: CurrentUser, session: SessionDep) -> list[SaleOut]:
    """Historique de ventes, en ligne et sur place (commandes payées seulement)."""
    seller_orders = session.scalars(
        select(SellerOrder)
        .join(Order, SellerOrder.order_id == Order.id)
        .where(SellerOrder.seller_user_id == user.id, Order.date_paid.is_not(None))
        .order_by(SellerOrder.id.desc())
    ).all()
    return _sales_out(session, seller_orders)


@router.post(
    "/in-person-sales",
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Item non disponible"}},
)
def create_in_person_sale(
    body: InPersonSaleIn, user: CurrentUser, session: SessionDep
) -> SaleOut:
    """Le vendeur enregistre des items vendus sur place, pour les retirer du site."""
    prices = {item.item_id: item.price for item in body.items}
    if len(prices) != len(body.items):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Un item est en double."
        )
    participation = session.scalar(
        select(Participation)
        .join(
            ParticipationStatus,
            Participation.participation_status_id == ParticipationStatus.id,
        )
        .where(
            Participation.id == body.participation_id,
            Participation.user_id == user.id,
            ParticipationStatus.name == RegistrationStatusName.APPROVED,
        )
    )
    if participation is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="Cette inscription n'existe pas ou n'est pas approuvée.",
        )
    seller_order = record_in_person_sale(session, participation, prices)
    return _sales_out(session, [seller_order])[0]


@router.post(
    "/seller-orders/{seller_order_id}/ready",
    responses={status.HTTP_409_CONFLICT: {"description": "Mauvais statut"}},
)
def mark_ready(seller_order_id: int, user: CurrentUser, session: SessionDep) -> SaleOut:
    """Le vendeur indique que les items sont prêts à récupérer."""
    order, seller_order, current = lock_seller_order(session, seller_order_id)
    if seller_order.seller_user_id != user.id:
        raise _not_found()
    if order.date_paid is None or current != SellerOrderStatusName.TO_PREPARE:
        raise _wrong_status(current)
    set_seller_order_status(session, seller_order, SellerOrderStatusName.READY)
    session.commit()
    return _sales_out(session, [seller_order])[0]


@router.post(
    "/seller-orders/{seller_order_id}/pickup",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_409_CONFLICT: {"description": "Mauvais statut"}},
)
def pick_up(
    seller_order_id: int, user: CurrentUser, session: SessionDep, stripe: StripeDep
) -> None:
    """Confirme la récupération, ce qui verse l'argent au vendeur.

    Réservé à l'acheteur ou à un responsable : le vendeur ne peut pas se payer seul.
    """
    order, seller_order, current = lock_seller_order(session, seller_order_id)
    is_seller = seller_order.seller_user_id == user.id
    if order.buyer_user_id != user.id and (
        is_seller or not _is_moderator(session, user, seller_order)
    ):
        raise _not_found()
    if order.date_paid is None or current not in AWAITING_PICKUP:
        raise _wrong_status(current)
    confirm_pickup(session, stripe, order, seller_order)
    session.commit()


@router.post(
    "/seller-orders/{seller_order_id}/refund",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_409_CONFLICT: {"description": "Mauvais statut"}},
)
def refund(
    seller_order_id: int,
    body: RefusalIn,
    user: CurrentUser,
    session: SessionDep,
    stripe: StripeDep,
) -> None:
    """Annule la partie d'un vendeur et rembourse l'acheteur.

    Le vendeur peut le faire avant la récupération, ou pour corriger une vente sur
    place. Ensuite, seul un responsable le peut (ex. item non conforme).
    """
    order, seller_order, current = lock_seller_order(session, seller_order_id)
    is_seller = seller_order.seller_user_id == user.id
    is_moderator = _is_moderator(session, user, seller_order)
    if not is_seller and not is_moderator:
        raise _not_found()
    if order.date_paid is None or current in CLOSED:
        raise _wrong_status(current)
    if (
        current == SellerOrderStatusName.PICKED_UP
        and order.channel == SaleMode.ONLINE
        and not is_moderator
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Après la récupération, seul un responsable peut rembourser.",
        )
    refund_seller_order(
        session,
        stripe,
        order,
        seller_order,
        reason=body.reason,
        requested_by=user,
    )
    session.commit()
