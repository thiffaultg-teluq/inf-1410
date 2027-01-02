"""Modèles SQLAlchemy (tables de la base de données).

Traduction progressive de schema-donnees.md : les noms y sont en PascalCase
(GarageSale.DateStart), et en snake_case dans la base (garage_sale.date_start).
Chaque modèle hérite de ventes_de_garage_api.db.Base ; Alembic les détecte
grâce à l'import de ce module dans migrations/env.py.
"""

from datetime import datetime, time
from enum import StrEnum
from string import ascii_uppercase, digits

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
)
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
