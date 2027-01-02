"""Fixtures communes : une base SQLite en mémoire et un client HTTP branché dessus.

Les tests n'ont donc pas besoin de PostgreSQL pour rouler.
"""

import hashlib
import hmac
import json
import sqlite3
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.db import get_session
from ventes_de_garage_api.grant_admin import grant_admin
from ventes_de_garage_api.main import app
from ventes_de_garage_api.models import SellerAccount, User
from ventes_de_garage_api.stripe_gateway import (
    Checkout,
    CheckoutLine,
    SellerCapabilities,
    StripeGateway,
)

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
MOT_DE_PASSE = "correct-horse-battery"

Connecter = Callable[[str], TestClient]


@pytest.fixture(scope="session")
def base_migree(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Base créée une seule fois par les vraies migrations, avec leurs références."""
    fichier = tmp_path_factory.mktemp("base") / "migree.db"
    with pytest.MonkeyPatch.context() as patch:
        # migrations/env.py lit l'adresse dans la configuration de l'API.
        patch.setenv("DATABASE_URL", f"sqlite:///{fichier.as_posix()}")
        get_settings.cache_clear()
        command.upgrade(Config(ALEMBIC_INI), "head")
    get_settings.cache_clear()
    return fichier


@pytest.fixture
def engine(base_migree: Path) -> Iterator[Engine]:
    """Copie en mémoire de la base migrée : chaque test part d'une base neuve."""

    def copier() -> sqlite3.Connection:
        memoire = sqlite3.connect(":memory:", check_same_thread=False)
        source = sqlite3.connect(base_migree)
        source.backup(memoire)
        source.close()
        return memoire

    engine = create_engine("sqlite://", creator=copier, poolclass=StaticPool)
    # SQLite ignore les clés étrangères par défaut, contrairement à PostgreSQL.
    event.listen(
        engine, "connect", lambda dbapi, _: dbapi.execute("PRAGMA foreign_keys=ON")
    )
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


SECRET_WEBHOOK = "whsec_test"


class FauxStripe(StripeGateway):
    """Retient les appels au lieu de les envoyer. Les webhooks restent vérifiés."""

    def __init__(self) -> None:
        self.sessions: dict[str, dict[str, Any]] = {}
        self.remboursements: dict[str, int] = {}
        # Argent versé aux vendeurs (compte, montant), puis repris.
        self.virements: dict[str, tuple[str, int]] = {}
        self.reprises: dict[str, int] = {}
        # Comptes vendeurs : vrai une fois le formulaire de Stripe complété.
        self.comptes: dict[str, bool] = {}
        self.en_panne = False

    def _appel(self) -> None:
        if self.en_panne:
            raise HTTPException(502, detail="panne")

    def create_checkout(
        self, user: User, payment_id: int, lines: list[CheckoutLine], expires_at: int
    ) -> Checkout:
        self._appel()
        session_id = f"cs_{len(self.sessions) + 1}"
        self.sessions[session_id] = {
            "id": session_id,
            "status": "open",
            "payment_status": "unpaid",
            "amount_total": sum(line.amount for line in lines),
            "payment_intent": f"pi_{session_id}",
            "customer": user.stripe_customer_id or f"cus_{user.id}",
            "metadata": {"payment_id": str(payment_id)},
        }
        return Checkout(session_id, f"https://stripe.test/{session_id}")

    def close_checkout(self, session_id: str) -> bool:
        self._appel()
        if self.sessions[session_id]["status"] == "open":
            self.sessions[session_id]["status"] = "expired"
        return self.sessions[session_id]["status"] != "complete"

    def refund(self, payment_intent_id: str, amount: int, idempotency_key: str) -> str:
        self._appel()
        self.remboursements[idempotency_key] = amount
        return f"re_{idempotency_key}"

    def transfer(
        self,
        payment_intent_id: str,
        account_id: str,
        amount: int,
        idempotency_key: str,
    ) -> str:
        self._appel()
        self.virements[f"tr_{idempotency_key}"] = (account_id, amount)
        return f"tr_{idempotency_key}"

    def reverse_transfer(
        self, transfer_id: str, amount: int, idempotency_key: str
    ) -> str:
        self._appel()
        assert self.virements[transfer_id][1] == amount
        self.reprises[transfer_id] = amount
        return f"trr_{idempotency_key}"

    def create_seller_account(self, user: User) -> str:
        self._appel()
        self.comptes[f"acct_{user.id}"] = False
        return f"acct_{user.id}"

    def create_onboarding_url(self, account_id: str) -> str:
        self._appel()
        return f"https://stripe.test/{account_id}"

    def get_seller_account(self, account_id: str) -> SellerCapabilities:
        self._appel()
        actif = self.comptes[account_id]
        return SellerCapabilities(charges_enabled=actif, payouts_enabled=actif)

    def payer(self, url: str) -> dict[str, Any]:
        """L'acheteur paie. Le webhook n'est pas encore envoyé."""
        checkout = self.sessions[url.rsplit("/", 1)[1]]
        assert checkout["status"] == "open"
        checkout |= {"status": "complete", "payment_status": "paid"}
        return checkout


@pytest.fixture
def stripe(client: TestClient) -> FauxStripe:
    faux = FauxStripe()
    app.dependency_overrides[StripeGateway] = lambda: faux
    return faux


EnvoyerWebhook = Callable[..., Any]


@pytest.fixture
def envoyer_webhook(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> EnvoyerWebhook:
    """Envoie un événement signé, comme le ferait Stripe."""
    monkeypatch.setattr(
        get_settings(), "stripe_webhook_secret", SecretStr(SECRET_WEBHOOK)
    )

    def _envoyer(
        objet: dict[str, Any],
        type_: str = "checkout.session.completed",
        id_: str | None = None,
        secret: str = SECRET_WEBHOOK,
    ) -> Any:
        corps = json.dumps(
            {
                "id": id_ or f"evt_{type_}_{objet['id']}",
                "type": type_,
                "data": {"object": objet},
            }
        )
        moment = int(time.time())
        signature = hmac.new(
            secret.encode(), f"{moment}.{corps}".encode(), hashlib.sha256
        ).hexdigest()
        return client.post(
            "/api/stripe/webhook",
            content=corps,
            headers={"Stripe-Signature": f"t={moment},v1={signature}"},
        )

    return _envoyer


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


@pytest.fixture
def admin(connecter: Connecter, session: Session) -> TestClient:
    client = connecter("Admin")
    grant_admin(session, "admin@example.com")
    return client


CreerVente = Callable[..., dict[str, Any]]


@pytest.fixture
def creer_vente(admin: TestClient) -> CreerVente:
    """Crée une vente ouverte aux inscriptions, dans une même région (J6S)."""
    region = admin.post(
        "/api/regions", json={"name": "Valleyfield", "postal_code_prefixes": ["J6S"]}
    ).json()

    def _creer_vente(**champs: Any) -> dict[str, Any]:
        response = admin.post(
            "/api/garage-sales",
            json={
                "region_id": region["id"],
                "title": "Vente du printemps",
                "registration_fee": 1500,
                "merchant_registration_fee": 5000,
                "date_start": "2027-05-15T08:00:00-04:00",
                "date_end": "2027-05-16T17:00:00-04:00",
            }
            | champs,
        )
        assert response.status_code == 201, response.text
        response = admin.put(
            f"/api/garage-sales/{response.json()['id']}/status",
            json={"status": "ouvert aux inscriptions"},
        )
        assert response.status_code == 200, response.text
        vente: dict[str, Any] = response.json()
        return vente

    return _creer_vente


def inscrire(client: TestClient, vente: dict[str, Any]) -> dict[str, Any]:
    """Inscrit un vendeur à une vente de garage."""
    response = client.post(
        f"/api/garage-sales/{vente['id']}/participations",
        json={
            "address": "12, rue Champlain",
            "postal_code": "J6S1A1",
            "hour_opening": "08:00:00",
            "hour_closing": "16:00:00",
        },
    )
    assert response.status_code == 201, response.text
    resultat: dict[str, Any] = response.json()
    return resultat


@pytest.fixture
def creer_item() -> Callable[..., dict[str, Any]]:
    """Crée un item, offert dans une inscription si elle est précisée."""

    def _creer_item(
        client: TestClient, inscription: dict[str, Any] | None = None, **champs: Any
    ) -> dict[str, Any]:
        response = client.post(
            "/api/items",
            json={
                "category_id": 6,
                "title": "Chaise berçante",
                "price": 2500,
                "condition": "bon",
                "sale_mode": "online",
            }
            | champs,
        )
        assert response.status_code == 201, response.text
        if inscription is not None:
            response = client.put(
                f"/api/items/{response.json()['id']}/participations/{inscription['id']}"
            )
            assert response.status_code == 200, response.text
        item: dict[str, Any] = response.json()
        return item

    return _creer_item


@pytest.fixture
def vendeur(
    connecter: Connecter, creer_vente: CreerVente, session: Session
) -> tuple[TestClient, dict[str, Any]]:
    """Vendeur et son inscription, approuvée parce que la vente est gratuite."""
    client = connecter("Vendeur")
    activer_vente_en_ligne(session, client)
    return client, inscrire(client, creer_vente(registration_fee=0))


def activer_vente_en_ligne(session: Session, client: TestClient) -> None:
    user_id = client.get("/api/users/me").json()["id"]
    session.add(
        SellerAccount(
            user_id=user_id,
            stripe_account_id=f"acct_{user_id}",
            charges_enabled=True,
            payouts_enabled=True,
            date_creation=datetime.now(UTC),
        )
    )
    session.commit()
