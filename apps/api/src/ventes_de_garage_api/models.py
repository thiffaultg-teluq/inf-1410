"""Modèles SQLAlchemy (tables de la base de données).

Traduction progressive de schema-donnees.md : les noms y sont en PascalCase
(GarageSale.DateStart), et en snake_case dans la base (garage_sale.date_start).
Chaque modèle hérite de ventes_de_garage_api.db.Base ; Alembic les détecte
grâce à l'import de ce module dans migrations/env.py.
"""

from datetime import datetime, time
from enum import StrEnum
from string import ascii_uppercase, digits
from typing import Any

from sqlalchemy import (
    CHAR,
    JSON,
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from ventes_de_garage_api.db import Base

# SQLite (utilisé par les tests) ne numérote automatiquement que les clés INTEGER.
BigIntId = BigInteger().with_variant(Integer, "sqlite")

# Listes SQL ('A', 'B', ...) pour la contrainte sur le format des préfixes.
_LETTERS = ", ".join(f"'{letter}'" for letter in ascii_uppercase)
_DIGITS = ", ".join(f"'{digit}'" for digit in digits)


class Region(Base):
    __tablename__ = "region"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    name: Mapped[str] = mapped_column(String(96))


class RegionPostalCodePrefix(Base):
    """Le préfixe est la clé primaire : il appartient à une seule région.

    La contrainte impose le format A1A en majuscules. Sans elle, « j6s » et « J6S »
    seraient deux préfixes différents, donc attribuables à deux régions.
    """

    __tablename__ = "region_postal_code_prefix"
    # Sans expression régulière : la syntaxe diffère entre PostgreSQL et SQLite.
    # Listes et non BETWEEN, qui accepte « É » selon la collation de PostgreSQL.
    __table_args__ = (
        CheckConstraint(
            "length(prefix) = 3"
            f" AND substr(prefix, 1, 1) IN ({_LETTERS})"
            f" AND substr(prefix, 2, 1) IN ({_DIGITS})"
            f" AND substr(prefix, 3, 1) IN ({_LETTERS})",
            name="prefix_format",
        ),
    )

    prefix: Mapped[str] = mapped_column(CHAR(3), primary_key=True)
    region_id: Mapped[int] = mapped_column(ForeignKey("region.id"), index=True)


class ReferenceTable(Base):
    """Liste de valeurs permises, remplie par une migration."""

    __abstract__ = True

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    name: Mapped[str] = mapped_column(String(56))


class GarageSaleStatusName(StrEnum):
    """Mêmes noms que dans la table garage_sale_status."""

    # Pas visible du public.
    DRAFT = "brouillon"
    OPEN = "ouvert aux inscriptions"
    ONGOING = "en cours"
    ENDED = "terminé"
    CANCELLED = "annulé"


class GarageSaleStatus(ReferenceTable):
    __tablename__ = "garage_sale_status"


class GarageSale(Base):
    __tablename__ = "garage_sale"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    region_id: Mapped[int] = mapped_column(ForeignKey("region.id"), index=True)
    title: Mapped[str] = mapped_column(String(96))
    garage_sale_status_id: Mapped[int] = mapped_column(
        ForeignKey("garage_sale_status.id"), index=True
    )
    # Montants en cents, avant taxes.
    registration_fee: Mapped[int]
    merchant_registration_fee: Mapped[int]
    date_start: Mapped[datetime]
    date_end: Mapped[datetime]


class User(Base):
    """Compte d'un utilisateur.

    « user » est un mot réservé de PostgreSQL : SQLAlchemy met les guillemets, mais
    il faut les écrire soi-même dans psql (SELECT * FROM "user").
    """

    __tablename__ = "user"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    first_name: Mapped[str] = mapped_column(String(96))
    last_name: Mapped[str] = mapped_column(String(96))
    # Toujours en minuscules (voir auth.py) : sinon, l'unicité serait contournable.
    email: Mapped[str] = mapped_column(String(160), unique=True)
    # Haché, jamais en clair.
    password: Mapped[str] = mapped_column(String(255))
    password_changed_on: Mapped[datetime]
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    date_creation: Mapped[datetime]


class PasswordReset(Base):
    """Demande de réinitialisation du mot de passe, utilisable une seule fois."""

    __tablename__ = "password_reset"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), index=True)
    # Empreinte SHA-256 du jeton : lire la base ne suffit pas pour s'en servir.
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    created_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
    expires_at: Mapped[datetime]


class Permission(Base):
    """Table de référence, remplie par la migration. Codes : voir permissions.py."""

    __tablename__ = "permission"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(64))


class Role(Base):
    """Table de référence, remplie par la migration."""

    __tablename__ = "role"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(String(255))


class RolePermission(Base):
    __tablename__ = "role_permission"

    role_id: Mapped[int] = mapped_column(ForeignKey("role.id"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(
        ForeignKey("permission.id"), primary_key=True
    )


class UserRole(Base):
    __tablename__ = "user_role"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), index=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("role.id"))
    # Nul : le rôle s'applique à toutes les régions.
    region_id: Mapped[int | None] = mapped_column(ForeignKey("region.id"))
    assigned_by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    date_assigned: Mapped[datetime]


class RegistrationStatusName(StrEnum):
    """Statuts d'une inscription à une vente de garage."""

    PENDING = "en attente de paiement"
    APPROVED = "approuvée"
    REFUSED = "refusée"
    CANCELLED = "annulée"


class RegistrationFees:
    """Frais d'inscription en cents, figés au moment de l'inscription."""

    fee_subtotal: Mapped[int]
    fee_gst: Mapped[int]
    fee_qst: Mapped[int]
    fee_total: Mapped[int]

    @declared_attr.directive
    def __table_args__(cls) -> tuple[CheckConstraint, ...]:
        return (
            CheckConstraint(
                "fee_total = fee_subtotal + fee_gst + fee_qst", name="fee_total"
            ),
        )


class ParticipationStatus(ReferenceTable):
    __tablename__ = "participation_status"


class Participation(RegistrationFees, Base):
    """Inscription d'un vendeur à une vente de garage."""

    __tablename__ = "participation"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), index=True)
    garage_sale_id: Mapped[int] = mapped_column(
        ForeignKey("garage_sale.id"), index=True
    )
    address: Mapped[str] = mapped_column(String(96))
    postal_code: Mapped[str] = mapped_column(CHAR(6))
    # Heure locale de la vente, sans fuseau horaire.
    hour_opening: Mapped[time]
    hour_closing: Mapped[time]
    description: Mapped[str] = mapped_column(Text)
    participation_status_id: Mapped[int] = mapped_column(
        ForeignKey("participation_status.id")
    )


class MerchantType(ReferenceTable):
    __tablename__ = "merchant_type"


class Merchant(Base):
    """Commerce local, géré par un utilisateur."""

    __tablename__ = "merchant"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), index=True)
    merchant_type_id: Mapped[int] = mapped_column(ForeignKey("merchant_type.id"))
    name: Mapped[str] = mapped_column(String(96))
    description: Mapped[str] = mapped_column(Text)
    address: Mapped[str] = mapped_column(String(96))
    postal_code: Mapped[str] = mapped_column(CHAR(6))
    phone: Mapped[str | None] = mapped_column(String(20))
    website: Mapped[str | None] = mapped_column(String(255))
    logo_url: Mapped[str | None] = mapped_column(String(500))
    date_creation: Mapped[datetime]


class MerchantParticipationStatus(ReferenceTable):
    """Mêmes noms que RegistrationStatusName."""

    __tablename__ = "merchant_participation_status"


class MerchantParticipation(RegistrationFees, Base):
    """Inscription d'un marchand, pour s'afficher sur la carte d'une vente."""

    __tablename__ = "merchant_participation"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchant.id"), index=True)
    garage_sale_id: Mapped[int] = mapped_column(
        ForeignKey("garage_sale.id"), index=True
    )
    banner_url: Mapped[str | None] = mapped_column(String(500))
    message: Mapped[str] = mapped_column(String(255))
    # Nom explicite : celui de la convention dépasse les 63 caractères de PostgreSQL.
    merchant_participation_status_id: Mapped[int] = mapped_column(
        ForeignKey(
            "merchant_participation_status.id", name="fk_merchant_participation_status"
        )
    )
    date_creation: Mapped[datetime]


class PaymentStatusName(StrEnum):
    PENDING = "en attente"
    PAID = "réussi"
    FAILED = "échoué"
    EXPIRED = "expiré"
    REFUNDED = "remboursé"
    PARTIALLY_REFUNDED = "partiellement remboursé"


class PaymentStatus(ReferenceTable):
    __tablename__ = "payment_status"


# Statuts « réussi » et « partiellement remboursé ». Un index ne peut pas lire une
# autre table : il utilise donc les id, fixés par la migration qui crée ces statuts.
_COLLECTED = text("payment_status_id IN (2, 6)")


def _single_collected_payment(column: str) -> Index:
    """Empêche de payer deux fois la même chose."""
    return Index(
        f"uq_payment_{column}_collected",
        column,
        unique=True,
        postgresql_where=_COLLECTED,
        sqlite_where=_COLLECTED,
    )


class Payment(Base):
    """Paiement Stripe Checkout. Aucune donnée de carte n'est conservée."""

    __tablename__ = "payment"
    __table_args__ = (
        CheckConstraint(
            "CASE WHEN participation_id IS NULL THEN 0 ELSE 1 END"
            " + CASE WHEN merchant_participation_id IS NULL THEN 0 ELSE 1 END"
            " + CASE WHEN order_id IS NULL THEN 0 ELSE 1 END = 1",
            name="single_target",
        ),
        _single_collected_payment("participation_id"),
        _single_collected_payment("merchant_participation_id"),
        _single_collected_payment("order_id"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), index=True)
    participation_id: Mapped[int | None] = mapped_column(
        ForeignKey("participation.id"), index=True
    )
    merchant_participation_id: Mapped[int | None] = mapped_column(
        ForeignKey("merchant_participation.id"), index=True
    )
    order_id: Mapped[int | None] = mapped_column(ForeignKey("order.id"), index=True)
    payment_status_id: Mapped[int] = mapped_column(ForeignKey("payment_status.id"))
    # En cents, taxes comprises.
    amount: Mapped[int]
    currency: Mapped[str] = mapped_column(CHAR(3))
    stripe_checkout_session_id: Mapped[str | None] = mapped_column(
        String(255), unique=True
    )
    stripe_payment_intent_id: Mapped[str | None] = mapped_column(
        String(255), unique=True
    )
    date_creation: Mapped[datetime]
    date_paid: Mapped[datetime | None]


class Refund(Base):
    __tablename__ = "refund"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payment.id"), index=True)
    # Renseigné si le remboursement vise la partie d'un seul vendeur.
    seller_order_id: Mapped[int | None] = mapped_column(
        ForeignKey("seller_order.id"), index=True
    )
    # En cents.
    amount: Mapped[int]
    reason: Mapped[str] = mapped_column(String(255))
    stripe_refund_id: Mapped[str] = mapped_column(String(255), unique=True)
    # Reprise de l'argent déjà versé au vendeur.
    stripe_transfer_reversal_id: Mapped[str | None] = mapped_column(
        String(255), unique=True
    )
    requested_by_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    date_creation: Mapped[datetime]


class StripeEvent(Base):
    """Journal des webhooks : un même événement n'est traité qu'une seule fois."""

    __tablename__ = "stripe_event"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    type: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql")
    )
    date_received: Mapped[datetime]
    # Nulle tant que l'événement n'a pas été traité avec succès.
    date_processed: Mapped[datetime | None]


class Category(Base):
    """Table de référence, remplie par la migration."""

    __tablename__ = "category"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    name: Mapped[str] = mapped_column(String(96))


class ItemStatusName(StrEnum):
    AVAILABLE = "disponible"
    # Pendant le passage à la caisse.
    RESERVED = "réservé"
    SOLD = "vendu"
    WITHDRAWN = "retiré"


class ItemStatus(ReferenceTable):
    __tablename__ = "item_status"


class SaleMode(StrEnum):
    # En ligne (et sur place).
    ONLINE = "online"
    # Sur place seulement.
    IN_PERSON = "in_person"


class ItemCondition(StrEnum):
    NEW = "neuf"
    LIKE_NEW = "comme neuf"
    GOOD = "bon"
    WORN = "usé"


class Item(Base):
    """Objet à vendre. Un item vendu n'est plus jamais modifié ni supprimé."""

    __tablename__ = "item"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("category.id"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    # En cents.
    price: Mapped[int]
    condition: Mapped[str] = mapped_column(String(20))
    item_status_id: Mapped[int] = mapped_column(ForeignKey("item_status.id"))
    sale_mode: Mapped[str] = mapped_column(String(20))
    date_creation: Mapped[datetime]


class ItemParticipation(Base):
    """Ventes de garage où l'item est offert."""

    __tablename__ = "item_participation"

    item_id: Mapped[int] = mapped_column(ForeignKey("item.id"), primary_key=True)
    participation_id: Mapped[int] = mapped_column(
        ForeignKey("participation.id"), primary_key=True, index=True
    )
    date_added: Mapped[datetime]


class ItemPhoto(Base):
    __tablename__ = "item_photo"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("item.id"), index=True)
    url: Mapped[str] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(SmallInteger)


class Keyword(Base):
    __tablename__ = "keyword"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    # Toujours en minuscules, pour éviter les doublons.
    label: Mapped[str] = mapped_column(String(50), unique=True)


class ItemKeyword(Base):
    __tablename__ = "item_keyword"

    item_id: Mapped[int] = mapped_column(ForeignKey("item.id"), primary_key=True)
    keyword_id: Mapped[int] = mapped_column(
        ForeignKey("keyword.id"), primary_key=True, index=True
    )


class SellerAccount(Base):
    """Compte Stripe Connect, pour recevoir l'argent des ventes en ligne."""

    __tablename__ = "seller_account"

    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), primary_key=True)
    stripe_account_id: Mapped[str] = mapped_column(String(255), unique=True)
    # Mis à jour par le webhook account.updated.
    charges_enabled: Mapped[bool]
    payouts_enabled: Mapped[bool]
    date_creation: Mapped[datetime]


class Cart(Base):
    """Panier d'un utilisateur (un seul chacun)."""

    __tablename__ = "cart"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), unique=True)
    date_creation: Mapped[datetime]
    date_updated: Mapped[datetime]


class CartItem(Base):
    """Pas de quantité : chaque item est un objet unique."""

    __tablename__ = "cart_item"

    cart_id: Mapped[int] = mapped_column(ForeignKey("cart.id"), primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("item.id"), primary_key=True, index=True
    )
    date_added: Mapped[datetime]


class OrderStatusName(StrEnum):
    PENDING = "en attente"
    PAID = "payée"
    EXPIRED = "expirée"
    CANCELLED = "annulée"
    REFUNDED = "remboursée"


class OrderStatus(ReferenceTable):
    __tablename__ = "order_status"


class Order(Base):
    """Commande d'un acheteur, qui peut contenir des items de plusieurs vendeurs.

    « order » est un mot réservé, comme « user » (voir User).
    """

    __tablename__ = "order"
    __table_args__ = (
        CheckConstraint("total = subtotal + service_fee + gst + qst", name="total"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    # Nul pour une vente sur place.
    buyer_user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"), index=True)
    order_status_id: Mapped[int] = mapped_column(ForeignKey("order_status.id"))
    # Mêmes valeurs que SaleMode.
    channel: Mapped[str] = mapped_column(String(20))
    # Montants en cents. Les taxes s'appliquent seulement aux frais de service.
    subtotal: Mapped[int]
    service_fee: Mapped[int]
    gst: Mapped[int]
    qst: Mapped[int]
    total: Mapped[int]
    currency: Mapped[str] = mapped_column(CHAR(3))
    date_creation: Mapped[datetime]
    date_paid: Mapped[datetime | None]


class SellerOrderStatusName(StrEnum):
    TO_PREPARE = "à préparer"
    READY = "prête à récupérer"
    PICKED_UP = "récupérée"
    CANCELLED = "annulée"
    REFUNDED = "remboursée"


class SellerOrderStatus(ReferenceTable):
    __tablename__ = "seller_order_status"


class SellerOrder(Base):
    """Partie d'une commande qui revient à un vendeur, pour un lieu de récupération."""

    __tablename__ = "seller_order"
    __table_args__ = (
        CheckConstraint(
            "payout_amount = subtotal - application_fee", name="payout_amount"
        ),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("order.id"), index=True)
    seller_user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), index=True)
    pickup_participation_id: Mapped[int] = mapped_column(
        ForeignKey("participation.id"), index=True
    )
    seller_order_status_id: Mapped[int] = mapped_column(
        ForeignKey("seller_order_status.id")
    )
    # Montants en cents.
    subtotal: Mapped[int]
    application_fee: Mapped[int]
    payout_amount: Mapped[int]
    stripe_transfer_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    date_picked_up: Mapped[datetime | None]


class OrderItem(Base):
    """Titre et prix sont copiés : l'historique reste exact si l'item change."""

    __tablename__ = "order_item"
    __table_args__ = (
        # Empêche de vendre deux fois le même item.
        Index(
            "uq_order_item_item_id_active",
            "item_id",
            unique=True,
            postgresql_where=text("is_active"),
            sqlite_where=text("is_active"),
        ),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    seller_order_id: Mapped[int] = mapped_column(
        ForeignKey("seller_order.id"), index=True
    )
    item_id: Mapped[int] = mapped_column(ForeignKey("item.id"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    # En cents.
    unit_price: Mapped[int]
    # Faux quand la vente est expirée, annulée ou remboursée. Un index ne peut pas lire
    # le statut dans une autre table, d'où cette colonne.
    is_active: Mapped[bool]
