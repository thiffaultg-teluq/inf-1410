"""Vraie passerelle et vrai SDK Stripe, avec des réponses HTTP simulées."""

import json
from collections.abc import Callable
from functools import partial
from typing import Any
from urllib.parse import parse_qs

import pytest
import stripe
from fastapi import HTTPException
from pydantic import SecretStr
from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.models import User
from ventes_de_garage_api.stripe_gateway import CheckoutLine, StripeGateway

Reponse = tuple[int, dict[str, Any]]


class FauxHttp(stripe.HTTPClient):
    name = "faux"

    def __init__(self, reponses: list[Reponse]) -> None:
        super().__init__()
        self.reponses = reponses
        self.requetes: list[tuple[str, str, dict[str, list[str]], Any]] = []

    def request(
        self, method: str, url: str, headers: Any, post_data: Any = None, **_: Any
    ) -> Any:
        chemin = url.removeprefix("https://api.stripe.com")
        self.requetes.append((method, chemin, parse_qs(post_data or ""), headers))
        code, corps = self.reponses.pop(0)
        return json.dumps(corps), code, {}

    def close(self) -> None:
        pass


Simuler = Callable[..., FauxHttp]


@pytest.fixture
def simuler(monkeypatch: pytest.MonkeyPatch) -> Simuler:
    def _simuler(*reponses: Reponse) -> FauxHttp:
        http = FauxHttp(list(reponses))
        monkeypatch.setattr(
            stripe, "StripeClient", partial(stripe.StripeClient, http_client=http)
        )
        monkeypatch.setattr(get_settings(), "stripe_secret_key", SecretStr("sk_test_x"))
        return http

    return _simuler


def session(statut: str) -> Reponse:
    return 200, {"id": "cs_1", "object": "checkout.session", "status": statut}


ERREUR: Reponse = (
    400,
    {"error": {"type": "invalid_request_error", "message": "non"}},
)


@pytest.mark.parametrize("client_id", [None, "cus_1"])
def test_ouvrir_une_page_de_paiement(simuler: Simuler, client_id: str | None) -> None:
    http = simuler(
        (200, {"id": "cs_1", "object": "checkout.session", "url": "https://pay/1"})
    )
    user = User(email="bob@example.com", stripe_customer_id=client_id)

    checkout = StripeGateway().create_checkout(
        user, 7, [CheckoutLine("Inscription", 1500), CheckoutLine("TPS", 0)], 1234
    )

    assert (checkout.session_id, checkout.url) == ("cs_1", "https://pay/1")
    [(methode, chemin, champs, _)] = http.requetes
    assert (methode.lower(), chemin) == ("post", "/v1/checkout/sessions")
    assert champs["metadata[payment_id]"] == ["7"]
    assert champs["line_items[0][price_data][unit_amount]"] == ["1500"]
    # Stripe n'a pas besoin d'une ligne à 0 $.
    assert "line_items[1][quantity]" not in champs
    if client_id is None:
        assert champs["customer_email"] == ["bob@example.com"]
    else:
        assert champs["customer"] == ["cus_1"]
        assert "customer_email" not in champs


@pytest.mark.parametrize(
    ("reponses", "fermee"),
    [
        ([session("open"), session("expired")], True),
        ([session("expired")], True),
        ([session("complete")], False),
        ([session("open"), ERREUR, session("complete")], False),
    ],
    ids=["ouverte", "déjà expirée", "payée", "payée entre les deux appels"],
)
def test_fermer_une_page_de_paiement(
    simuler: Simuler, reponses: list[Reponse], fermee: bool
) -> None:
    http = simuler(*reponses)

    assert StripeGateway().close_checkout("cs_1") is fermee
    assert http.reponses == []


def test_rembourser_avec_une_cle_d_idempotence(simuler: Simuler) -> None:
    http = simuler((200, {"id": "re_1", "object": "refund"}))

    assert StripeGateway().refund("pi_1", 1725, "cle") == "re_1"

    [(_, chemin, champs, entetes)] = http.requetes
    assert chemin == "/v1/refunds"
    assert champs == {"payment_intent": ["pi_1"], "amount": ["1725"]}
    assert entetes["Idempotency-Key"] == "cle"


def test_verser_et_reprendre_la_part_du_vendeur(simuler: Simuler) -> None:
    http = simuler(
        (200, {"id": "pi_1", "object": "payment_intent", "latest_charge": "ch_1"}),
        (200, {"id": "tr_1", "object": "transfer"}),
        (200, {"id": "trr_1", "object": "transfer_reversal"}),
    )
    passerelle = StripeGateway()

    assert passerelle.transfer("pi_1", "acct_1", 2850, "cle") == "tr_1"
    assert passerelle.reverse_transfer("tr_1", 2850, "cle-2") == "trr_1"

    _, (_, chemin, champs, entetes), (_, chemin_reprise, montant, _) = http.requetes
    assert chemin == "/v1/transfers"
    assert champs == {
        "amount": ["2850"],
        "currency": ["cad"],
        "destination": ["acct_1"],
        "source_transaction": ["ch_1"],
    }
    assert entetes["Idempotency-Key"] == "cle"
    assert chemin_reprise == "/v1/transfers/tr_1/reversals"
    assert montant == {"amount": ["2850"]}


def test_compte_vendeur(simuler: Simuler) -> None:
    http = simuler(
        (200, {"id": "acct_1", "object": "account"}),
        (200, {"object": "account_link", "url": "https://connect/1"}),
        (
            200,
            {
                "id": "acct_1",
                "object": "account",
                "charges_enabled": True,
                "payouts_enabled": False,
            },
        ),
    )
    passerelle = StripeGateway()

    compte = passerelle.create_seller_account(User(id=3, email="bob@example.com"))
    assert compte == "acct_1"
    assert passerelle.create_onboarding_url(compte) == "https://connect/1"
    etat = passerelle.get_seller_account(compte)
    assert (etat.charges_enabled, etat.payouts_enabled) == (True, False)

    assert [chemin for _, chemin, _, _ in http.requetes] == [
        "/v1/accounts",
        "/v1/account_links",
        "/v1/accounts/acct_1",
    ]


def test_erreur_de_stripe(simuler: Simuler) -> None:
    simuler(ERREUR)

    with pytest.raises(HTTPException) as erreur:
        StripeGateway().refund("pi_1", 1725, "cle")

    assert erreur.value.status_code == 502
