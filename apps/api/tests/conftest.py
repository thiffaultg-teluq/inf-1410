"""Fixtures communes : une base SQLite en mémoire et un client HTTP branché dessus.

Les tests n'ont donc pas besoin de PostgreSQL pour rouler.
"""

from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from ventes_de_garage_api import models  # noqa: F401  (enregistre les tables dans Base.metadata)
from ventes_de_garage_api.db import Base, get_session
from ventes_de_garage_api.main import app

MOT_DE_PASSE = "correct-horse-battery"

Connecter = Callable[[str], TestClient]


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # SQLite ignore les clés étrangères par défaut, contrairement à PostgreSQL.
    event.listen(
        engine, "connect", lambda dbapi, _: dbapi.execute("PRAGMA foreign_keys=ON")
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    # Mêmes options que SessionLocal (db.py).
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_session() -> Iterator[Session]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    # https : le cookie de connexion est « Secure ».
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def connecter(client: TestClient) -> Connecter:
    """Crée un compte et renvoie un client connecté, avec ses propres cookies."""

    def _connecter(prenom: str) -> TestClient:
        nouveau = TestClient(app, base_url="https://testserver")
        response = nouveau.post(
            "/api/auth/register",
            json={
                "first_name": prenom,
                "last_name": "Test",
                "email": f"{prenom.lower()}@example.com",
                "password": MOT_DE_PASSE,
            },
        )
        assert response.status_code == 201, response.text
        return nouveau

    return _connecter
