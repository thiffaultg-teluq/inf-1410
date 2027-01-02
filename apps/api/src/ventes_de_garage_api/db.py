"""Connexion à la base de données.

Choix volontaire : SQLAlchemy en mode *synchrone* partout (voir ADR-0003,
conséquences négatives : éviter de mélanger code async et sync). FastAPI
exécute les routes synchrones dans un pool de threads.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated, Any, ClassVar

from fastapi import Depends
from sqlalchemy import DateTime, Dialect, MetaData, TypeDecorator, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ventes_de_garage_api.config import get_settings


class UtcDateTime(TypeDecorator[datetime]):
    """Date avec fuseau horaire, toujours relue en UTC.

    SQLite (tests) ne conserve pas le fuseau et PostgreSQL renvoie celui de la
    connexion : sans ce type, comparer deux dates dépendrait de la base utilisée.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Une date enregistrée doit avoir un fuseau horaire.")
        return value.astimezone(UTC)

    def process_result_value(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class Base(DeclarativeBase):
    """Classe de base de tous les modèles (tables). Alembic lit Base.metadata."""

    type_annotation_map: ClassVar[dict[Any, Any]] = {datetime: UtcDateTime}

    # Noms de contraintes prévisibles, pour qu'une migration puisse les modifier.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Dépendance FastAPI : une session par requête, fermée à la fin."""
    with SessionLocal() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
