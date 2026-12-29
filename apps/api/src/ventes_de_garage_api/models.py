"""Modèles SQLAlchemy (tables de la base de données).

Traduction progressive de schema-donnees.md : les noms y sont en PascalCase
(GarageSale.DateStart), et en snake_case dans la base (garage_sale.date_start).
Chaque modèle hérite de ventes_de_garage_api.db.Base ; Alembic les détecte
grâce à l'import de ce module dans migrations/env.py.
"""

from datetime import datetime

from sqlalchemy import CHAR, BigInteger, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ventes_de_garage_api.db import Base

# SQLite (utilisé par les tests) ne numérote automatiquement que les clés INTEGER.
BigIntId = BigInteger().with_variant(Integer, "sqlite")


class Region(Base):
    __tablename__ = "region"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    name: Mapped[str] = mapped_column(String(96))


class RegionPostalCodePrefix(Base):
    """Le préfixe est la clé primaire : il appartient à une seule région."""

    __tablename__ = "region_postal_code_prefix"

    prefix: Mapped[str] = mapped_column(CHAR(3), primary_key=True)
    region_id: Mapped[int] = mapped_column(ForeignKey("region.id"), index=True)


class GarageSaleStatus(Base):
    """Table de référence, remplie par la migration."""

    __tablename__ = "garage_sale_status"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    name: Mapped[str] = mapped_column(String(56))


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
    date_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    date_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
