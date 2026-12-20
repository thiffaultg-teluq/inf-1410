"""Connexion à la base de données.

Choix volontaire : SQLAlchemy en mode *synchrone* partout (voir ADR-0003,
conséquences négatives : éviter de mélanger code async et sync). FastAPI
exécute les routes synchrones dans un pool de threads.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ventes_de_garage_api.config import get_settings


class Base(DeclarativeBase):
    """Classe de base de tous les modèles (tables). Alembic lit Base.metadata."""


engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Dépendance FastAPI : une session par requête, fermée à la fin."""
    with SessionLocal() as session:
        yield session
