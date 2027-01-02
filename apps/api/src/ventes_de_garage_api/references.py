"""Accès aux tables de référence (statuts, types, etc.) par leur nom."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ventes_de_garage_api.models import ReferenceTable


def reference_id(session: Session, table: type[ReferenceTable], name: str) -> int:
    """Id d'une valeur de référence. Erreur si la migration ne l'a pas créée."""
    return session.scalars(
        select(table.id).where(table.name == name).order_by(table.id).limit(1)
    ).one()
