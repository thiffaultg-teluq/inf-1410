from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import update
from sqlalchemy.orm import Session
from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.models import SellerAccount

Connecter = Callable[[str], TestClient]
EnvoyerWebhook = Callable[..., Any]
URL = "/api/users/me/seller-account"


def test_activer_son_compte(
    connecter: Connecter, stripe: Any, envoyer_webhook: EnvoyerWebhook
) -> None:
    bob = connecter("Bob")
    assert bob.get(URL).json()["created"] is False

    page = bob.post(f"{URL}/onboarding").json()["url"]
    # Reprendre le formulaire ne crée pas un deuxième compte.
    assert bob.post(f"{URL}/onboarding").json()["url"] == page

    [compte] = stripe.comptes
    assert page == f"https://stripe.test/{compte}"
    etat = bob.get(URL).json()
    assert (etat["created"], etat["can_sell_online"]) == (True, False)

    stripe.comptes[compte] = True
    assert envoyer_webhook({"id": compte}, "account.updated").status_code == 204

    assert bob.get(URL).json()["can_sell_online"] is True


def test_webhook_d_un_compte_inconnu(
    stripe: Any, envoyer_webhook: EnvoyerWebhook
) -> None:
    assert envoyer_webhook({"id": "acct_x"}, "account.updated").status_code == 204


def test_webhook_connect_a_son_propre_secret(
    stripe: Any, envoyer_webhook: EnvoyerWebhook, monkeypatch: pytest.MonkeyPatch
) -> None:
    evenement = ({"id": "acct_x"}, "account.updated")
    assert envoyer_webhook(*evenement, secret="whsec_connect").status_code == 400

    monkeypatch.setattr(
        get_settings(), "stripe_connect_webhook_secret", SecretStr("whsec_connect")
    )

    assert envoyer_webhook(*evenement, secret="whsec_connect").status_code == 204


def test_sans_compte_actif_les_items_ne_s_achetent_pas(
    connecter: Connecter,
    vendeur: tuple[TestClient, dict[str, Any]],
    creer_item: Callable[..., dict[str, Any]],
    session: Session,
) -> None:
    alice = connecter("Alice")
    lien = f"/api/cart/items/{creer_item(*vendeur)['id']}"
    assert alice.put(lien).status_code == 200

    session.execute(update(SellerAccount).values(payouts_enabled=False))
    session.commit()

    assert alice.get("/api/cart").json()["items"][0]["available"] is False
    assert alice.put(lien).status_code == 404
    # L'item reste visible : il peut encore être acheté sur place.
    assert len(alice.get("/api/items").json()) == 1
