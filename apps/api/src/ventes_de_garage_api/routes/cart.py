"""Panier de l'acheteur. Un item au panier n'est pas réservé."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import Select, delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ventes_de_garage_api.auth import CurrentUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.models import (
    Cart,
    CartItem,
    Item,
    ItemParticipation,
    ItemStatus,
    ItemStatusName,
    SaleMode,
    User,
)
from ventes_de_garage_api.routes.items import (
    ItemOut,
    items_out,
    items_with_details,
    offered_participations,
)
from ventes_de_garage_api.routes.seller_account import online_seller_ids

router = APIRouter(prefix="/cart", tags=["panier"])


class CartItemOut(BaseModel):
    item: ItemOut
    # Faux si l'item a été vendu, réservé ou retiré depuis son ajout.
    available: bool


class CartOut(BaseModel):
    items: list[CartItemOut]
    # En cents, pour les items encore disponibles.
    subtotal: int


def purchasable_item_ids() -> Select[int]:
    """Items qui peuvent être achetés en ligne en ce moment."""
    return (
        select(Item.id)
        .join(ItemStatus, Item.item_status_id == ItemStatus.id)
        .where(
            ItemStatus.name == ItemStatusName.AVAILABLE,
            Item.sale_mode == SaleMode.ONLINE,
            Item.user_id.in_(online_seller_ids()),
            Item.id.in_(
                offered_participations().with_only_columns(ItemParticipation.item_id)
            ),
        )
    )


def lock_cart(session: Session, user: User) -> Cart:
    """Verrouille le panier de l'utilisateur, créé au besoin."""
    query = select(Cart).where(Cart.user_id == user.id).with_for_update()
    cart = session.scalar(query)
    if cart is not None:
        return cart
    now = datetime.now(UTC)
    try:
        with session.begin_nested():
            cart = Cart(user_id=user.id, date_creation=now, date_updated=now)
            session.add(cart)
            session.flush()
            return cart
    except IntegrityError:
        # Une autre requête vient de créer le panier.
        return session.scalars(query).one()


def _cart_out(session: Session, user: User) -> CartOut:
    rows = (
        session.execute(
            items_with_details()
            .join(CartItem, CartItem.item_id == Item.id)
            .join(Cart, CartItem.cart_id == Cart.id)
            .where(Cart.user_id == user.id)
            .order_by(CartItem.date_added, Item.id)
        )
        .tuples()
        .all()
    )
    ids = [item.id for item, _, _ in rows]
    purchasable = set(session.scalars(purchasable_item_ids().where(Item.id.in_(ids))))
    items = [
        CartItemOut(item=item, available=item.id in purchasable)
        for item in items_out(session, rows, public=True)
    ]
    return CartOut(
        items=items, subtotal=sum(line.item.price for line in items if line.available)
    )


@router.get("")
def get_cart(user: CurrentUser, session: SessionDep) -> CartOut:
    return _cart_out(session, user)


@router.put(
    "/items/{item_id}",
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Item non offert en ligne"},
        status.HTTP_409_CONFLICT: {"description": "Son propre item"},
    },
)
def add_to_cart(item_id: int, user: CurrentUser, session: SessionDep) -> CartOut:
    if session.scalar(purchasable_item_ids().where(Item.id == item_id)) is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cet item n'est pas offert en ligne."
        )
    if session.get_one(Item, item_id).user_id == user.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Vous ne pouvez pas acheter votre propre item.",
        )
    cart = lock_cart(session, user)
    if session.get(CartItem, (cart.id, item_id)) is None:
        cart.date_updated = datetime.now(UTC)
        session.add(
            CartItem(cart_id=cart.id, item_id=item_id, date_added=cart.date_updated)
        )
    session.commit()
    return _cart_out(session, user)


@router.delete("/items/{item_id}")
def remove_from_cart(item_id: int, user: CurrentUser, session: SessionDep) -> CartOut:
    cart = lock_cart(session, user)
    session.execute(
        delete(CartItem).where(CartItem.cart_id == cart.id, CartItem.item_id == item_id)
    )
    cart.date_updated = datetime.now(UTC)
    session.commit()
    return _cart_out(session, user)


@router.delete("")
def empty_cart(user: CurrentUser, session: SessionDep) -> CartOut:
    cart = lock_cart(session, user)
    session.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
    cart.date_updated = datetime.now(UTC)
    session.commit()
    return _cart_out(session, user)
