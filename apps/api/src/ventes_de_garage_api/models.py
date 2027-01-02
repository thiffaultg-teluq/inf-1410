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
