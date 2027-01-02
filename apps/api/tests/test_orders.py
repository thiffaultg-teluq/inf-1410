from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from ventes_de_garage_api.config import get_settings

Json = dict[str, Any]
Connecter = Callable[[str], TestClient]
CreerItem = Callable[..., Json]
CreerVente = Callable[..., Json]
EnvoyerWebhook = Callable[..., Any]
Vendeur = tuple[TestClient, Json]


@pytest.fixture
def acheteur(connecter: Connecter) -> TestClient:
    return connecter("Alice")


@pytest.fixture
def frais(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "service_fee_percent", Decimal(10))
    monkeypatch.setattr(get_settings(), "commission_percent", Decimal(5))


def passer_a_la_caisse(client: TestClient, *items: Json) -> str:
    """Ajoute les items au panier et renvoie l'adresse de la page de paiement."""
    for item in items:
        assert client.put(f"/api/cart/items/{item['id']}").status_code == 200
    response = client.post("/api/cart/checkout")
    assert response.status_code == 200, response.text
    url: str = response.json()["url"]
    return url


def statut_item(vendeur: Vendeur, item: Json) -> str:
    statut: str = vendeur[0].get(f"/api/items/{item['id']}").json()["status"]
    return statut


def commande(client: TestClient) -> Json:
    """Dernière commande de l'acheteur."""
    resultat: Json = client.get("/api/users/me/orders").json()[0]
    return resultat


@pytest.fixture
def acheter(
    acheteur: TestClient, stripe: Any, envoyer_webhook: EnvoyerWebhook
) -> Callable[..., Json]:
    """Alice achète et paie les items. Renvoie sa commande."""

    def _acheter(*items: Json) -> Json:
        url = passer_a_la_caisse(acheteur, *items)
        assert envoyer_webhook(stripe.payer(url)).status_code == 204
        return commande(acheteur)

    return _acheter


Acheter = Callable[..., Json]


@pytest.mark.usefixtures("frais")
def test_achat_complet(
    acheteur: TestClient,
    vendeur: Vendeur,
    creer_item: CreerItem,
    stripe: Any,
    envoyer_webhook: EnvoyerWebhook,
) -> None:
    chaise = creer_item(*vendeur, title="Chaise", price=2000)
    lampe = creer_item(*vendeur, title="Lampe", price=1000)

    url = passer_a_la_caisse(acheteur, chaise, lampe)

    en_attente = commande(acheteur)
    assert en_attente["status"] == "en attente"
    # Les taxes s'appliquent seulement aux frais de service.
    montants = ("subtotal", "service_fee", "gst", "qst", "total")
    assert [en_attente[m] for m in montants] == [3000, 300, 15, 30, 3345]
    assert statut_item(vendeur, chaise) == "réservé"
    # Le vendeur ne voit pas encore la vente.
    assert vendeur[0].get("/api/users/me/sales").json() == []

    paiement = stripe.payer(url)
    assert paiement["amount_total"] == 3345
    assert envoyer_webhook(paiement).status_code == 204
    # Le même paiement annoncé par un autre événement ne change rien.
    assert envoyer_webhook(paiement, id_="evt_autre").status_code == 204

    payee = commande(acheteur)
    assert payee["status"] == "payée"
    assert acheteur.get(f"/api/orders/{payee['id']}").json() == payee
    assert statut_item(vendeur, chaise) == "vendu"
    assert acheteur.get("/api/cart").json()["items"] == []
    [trace] = acheteur.get("/api/users/me/payments").json()
    assert (trace["order_id"], trace["status"]) == (payee["id"], "réussi")

    [vente] = vendeur[0].get("/api/users/me/sales").json()
    assert vente["status"] == "à préparer"
    assert vente["buyer_first_name"] == "Alice"
    assert (vente["application_fee"], vente["payout_amount"]) == (150, 2850)
    [partie] = payee["seller_orders"]
    # La commission ne regarde pas l'acheteur.
    assert "application_fee" not in partie
    assert partie["pickup"]["address"] == "12, rue Champlain"
    assert [item["title"] for item in partie["items"]] == ["Chaise", "Lampe"]

    chemin = f"/api/seller-orders/{partie['id']}"
    assert vendeur[0].post(f"{chemin}/ready").json()["status"] == "prête à récupérer"
    assert vendeur[0].post(f"{chemin}/ready").status_code == 409
    assert stripe.virements == {}
    assert acheteur.post(f"{chemin}/pickup").status_code == 204
    assert acheteur.post(f"{chemin}/pickup").status_code == 409
    assert [montant for _, montant in stripe.virements.values()] == [2850]
    assert commande(acheteur)["seller_orders"][0]["status"] == "récupérée"


def test_une_partie_par_vendeur(
    connecter: Connecter,
    vendeur: Vendeur,
    creer_item: CreerItem,
    creer_vente: CreerVente,
    acheter: Acheter,
) -> None:
    client, inscription = vendeur
    # Deux ventes pour un même vendeur : deux lieux de récupération.
    autre_vente = creer_vente(registration_fee=0, title="Autre vente")
    autre = client.post(
        f"/api/garage-sales/{autre_vente['id']}/participations",
        json={
            "address": "40, rue Victoria",
            "postal_code": "J6S1A1",
            "hour_opening": "08:00:00",
            "hour_closing": "16:00:00",
        },
    ).json()
    chaise = creer_item(client, inscription, price=2000)
    lampe = creer_item(client, autre, price=1000)

    achat = acheter(chaise, lampe)

    assert [
        (partie["subtotal"], partie["pickup"]["address"])
        for partie in achat["seller_orders"]
    ] == [(2000, "12, rue Champlain"), (1000, "40, rue Victoria")]


def test_item_deja_reserve(
    acheteur: TestClient,
    connecter: Connecter,
    vendeur: Vendeur,
    creer_item: CreerItem,
    stripe: Any,
) -> None:
    chaise = creer_item(*vendeur, title="Chaise")
    eve = connecter("Eve")
    eve.put(f"/api/cart/items/{chaise['id']}")
    passer_a_la_caisse(acheteur, chaise)

    response = eve.post("/api/cart/checkout")

    assert response.status_code == 409
    assert "Chaise" in response.json()["detail"]
    assert eve.get("/api/users/me/orders").json() == []


def test_panier_refuse(
    acheteur: TestClient, vendeur: Vendeur, creer_item: CreerItem, stripe: Any
) -> None:
    assert acheteur.post("/api/cart/checkout").status_code == 409

    gratuit = creer_item(*vendeur, price=0)
    acheteur.put(f"/api/cart/items/{gratuit['id']}")
    assert acheteur.post("/api/cart/checkout").status_code == 409
    assert statut_item(vendeur, gratuit) == "disponible"


def test_recommencer_annule_la_commande_precedente(
    acheteur: TestClient, vendeur: Vendeur, creer_item: CreerItem, stripe: Any
) -> None:
    chaise = creer_item(*vendeur)
    passer_a_la_caisse(acheteur, chaise)
    passer_a_la_caisse(acheteur)

    statuts = [c["status"] for c in acheteur.get("/api/users/me/orders").json()]
    assert statuts == ["en attente", "annulée"]
    assert [s["status"] for s in stripe.sessions.values()] == ["expired", "open"]


def test_stripe_en_panne(
    acheteur: TestClient, vendeur: Vendeur, creer_item: CreerItem, stripe: Any
) -> None:
    chaise = creer_item(*vendeur)
    acheteur.put(f"/api/cart/items/{chaise['id']}")
    stripe.en_panne = True

    assert acheteur.post("/api/cart/checkout").status_code == 502

    # Rien n'est réservé.
    assert acheteur.get("/api/users/me/orders").json() == []
    assert statut_item(vendeur, chaise) == "disponible"


def test_annuler_avant_de_payer(
    acheteur: TestClient,
    connecter: Connecter,
    vendeur: Vendeur,
    creer_item: CreerItem,
    stripe: Any,
) -> None:
    chaise = creer_item(*vendeur)
    passer_a_la_caisse(acheteur, chaise)
    chemin = f"/api/orders/{commande(acheteur)['id']}"
    eve = connecter("Eve")
    assert eve.get(chemin).status_code == 404
    assert eve.post(f"{chemin}/cancel").status_code == 404

    assert acheteur.post(f"{chemin}/cancel").json()["status"] == "annulée"

    assert statut_item(vendeur, chaise) == "disponible"
    assert acheteur.post(f"{chemin}/cancel").status_code == 409


@pytest.mark.parametrize(
    ("evenement", "paiement"),
    [
        ("checkout.session.expired", "expiré"),
        ("checkout.session.async_payment_failed", "échoué"),
    ],
)
def test_paiement_abandonne(
    acheteur: TestClient,
    vendeur: Vendeur,
    creer_item: CreerItem,
    stripe: Any,
    envoyer_webhook: EnvoyerWebhook,
    evenement: str,
    paiement: str,
) -> None:
    chaise = creer_item(*vendeur)
    passer_a_la_caisse(acheteur, chaise)

    envoyer_webhook(stripe.sessions["cs_1"], evenement)

    assert commande(acheteur)["status"] == "expirée"
    assert acheteur.get("/api/users/me/payments").json()[0]["status"] == paiement
    assert statut_item(vendeur, chaise) == "disponible"


def test_paiement_recu_pendant_l_annulation(
    acheteur: TestClient,
    vendeur: Vendeur,
    creer_item: CreerItem,
    stripe: Any,
    envoyer_webhook: EnvoyerWebhook,
) -> None:
    url = passer_a_la_caisse(acheteur, creer_item(*vendeur))
    checkout = stripe.payer(url)

    # Payée chez Stripe, mais le webhook n'est pas encore arrivé.
    id_ = commande(acheteur)["id"]
    assert acheteur.post(f"/api/orders/{id_}/cancel").status_code == 409
    assert acheteur.post("/api/cart/checkout").status_code == 409

    envoyer_webhook(checkout)
    assert commande(acheteur)["status"] == "payée"


def test_paiement_recu_apres_l_expiration(
    acheteur: TestClient,
    vendeur: Vendeur,
    creer_item: CreerItem,
    stripe: Any,
    envoyer_webhook: EnvoyerWebhook,
) -> None:
    chaise = creer_item(*vendeur, price=2500)
    url = passer_a_la_caisse(acheteur, chaise)
    envoyer_webhook(stripe.sessions["cs_1"], "checkout.session.expired")

    envoyer_webhook(stripe.payer(url))

    # Remboursé au complet, et l'item reste en vente.
    assert list(stripe.remboursements.values()) == [2500]
    assert commande(acheteur)["status"] == "expirée"
    assert statut_item(vendeur, chaise) == "disponible"


def test_le_vendeur_ne_peut_pas_confirmer_la_recuperation(
    admin: TestClient,
    connecter: Connecter,
    vendeur: Vendeur,
    creer_item: CreerItem,
    acheter: Acheter,
    stripe: Any,
) -> None:
    [partie] = acheter(creer_item(*vendeur))["seller_orders"]
    chemin = f"/api/seller-orders/{partie['id']}"

    for client in (vendeur[0], connecter("Eve")):
        assert client.post(f"{chemin}/pickup").status_code == 404
    assert connecter("Bob").post(f"{chemin}/ready").status_code == 404
    assert stripe.virements == {}

    # Un responsable peut le faire à la place de l'acheteur.
    assert admin.post(f"{chemin}/pickup").status_code == 204


@pytest.mark.usefixtures("frais")
def test_rembourser_un_vendeur_puis_l_autre(
    acheteur: TestClient,
    connecter: Connecter,
    vendeur: Vendeur,
    creer_item: CreerItem,
    creer_vente: CreerVente,
    acheter: Acheter,
    stripe: Any,
) -> None:
    client, inscription = vendeur
    autre_vente = creer_vente(registration_fee=0)
    autre = client.post(
        f"/api/garage-sales/{autre_vente['id']}/participations",
        json={
            "address": "40, rue Victoria",
            "postal_code": "J6S1A1",
            "hour_opening": "08:00:00",
            "hour_closing": "16:00:00",
        },
    ).json()
    chaise = creer_item(client, inscription, price=2000)
    lampe = creer_item(client, autre, price=1000)
    premiere, seconde = acheter(chaise, lampe)["seller_orders"]
    motif = {"reason": "Item brisé"}

    def rembourser(partie: Json) -> int:
        chemin = f"/api/seller-orders/{partie['id']}/refund"
        code: int = client.post(chemin, json=motif).status_code
        return code

    eve = connecter("Eve")
    chemin = f"/api/seller-orders/{premiere['id']}/refund"
    assert eve.post(chemin, json=motif).status_code == 404
    assert rembourser(premiere) == 204
    assert rembourser(premiere) == 409

    assert commande(acheteur)["status"] == "payée"
    [paiement] = acheteur.get("/api/users/me/payments").json()
    assert paiement["status"] == "partiellement remboursé"
    assert paiement["refunded_amount"] == 2000
    assert statut_item(vendeur, chaise) == "disponible"
    assert statut_item(vendeur, lampe) == "vendu"

    assert rembourser(seconde) == 204

    # Les frais de service suivent la dernière partie.
    assert list(stripe.remboursements.values()) == [2000, 1345]
    assert commande(acheteur)["status"] == "remboursée"
    assert acheteur.get("/api/users/me/payments").json()[0]["status"] == "remboursé"


def test_rembourser_apres_la_recuperation(
    admin: TestClient,
    acheteur: TestClient,
    vendeur: Vendeur,
    creer_item: CreerItem,
    acheter: Acheter,
    stripe: Any,
) -> None:
    chaise = creer_item(*vendeur, price=2500)
    [partie] = acheter(chaise)["seller_orders"]
    chemin = f"/api/seller-orders/{partie['id']}"
    acheteur.post(f"{chemin}/pickup")
    motif = {"reason": "Item non conforme"}

    assert vendeur[0].post(f"{chemin}/refund", json=motif).status_code == 403
    assert acheteur.post(f"{chemin}/refund", json=motif).status_code == 404
    assert admin.post(f"{chemin}/refund", json=motif).status_code == 204

    # L'argent est repris au vendeur. L'acheteur a l'item : il n'est pas remis en vente.
    assert list(stripe.reprises.values()) == [2500]
    assert list(stripe.remboursements.values()) == [2500]
    assert statut_item(vendeur, chaise) == "vendu"


def test_racheter_un_item_rembourse(
    vendeur: Vendeur, creer_item: CreerItem, acheter: Acheter, stripe: Any
) -> None:
    chaise = creer_item(*vendeur)
    [partie] = acheter(chaise)["seller_orders"]
    vendeur[0].post(
        f"/api/seller-orders/{partie['id']}/refund", json={"reason": "Erreur"}
    )

    assert acheter(chaise)["status"] == "payée"


def test_annuler_la_vente_de_garage_rembourse_les_commandes(
    admin: TestClient,
    acheteur: TestClient,
    connecter: Connecter,
    vendeur: Vendeur,
    creer_item: CreerItem,
    acheter: Acheter,
    stripe: Any,
) -> None:
    acheter(creer_item(*vendeur, price=2500))
    eve = connecter("Eve")
    passer_a_la_caisse(eve, creer_item(*vendeur))

    response = admin.put(
        f"/api/garage-sales/{vendeur[1]['garage_sale_id']}/status",
        json={"status": "annulé"},
    )

    assert response.status_code == 200, response.text
    assert commande(acheteur)["status"] == "remboursée"
    assert list(stripe.remboursements.values()) == [2500]
    # Pas encore payée : la page de paiement est fermée.
    assert commande(eve)["status"] == "annulée"
    assert stripe.sessions["cs_2"]["status"] == "expired"


def test_vente_sur_place(
    connecter: Connecter, vendeur: Vendeur, creer_item: CreerItem, stripe: Any
) -> None:
    client, inscription = vendeur
    chaise = creer_item(client, inscription, sale_mode="in_person", price=2500)
    corps = {
        "participation_id": inscription["id"],
        "items": [{"item_id": chaise["id"], "price": 2000}],
    }
    eve = connecter("Eve")
    assert eve.post("/api/in-person-sales", json=corps).status_code == 404

    response = client.post("/api/in-person-sales", json=corps)

    assert response.status_code == 201, response.text
    vente = response.json()
    assert (vente["channel"], vente["status"]) == ("in_person", "récupérée")
    assert (vente["buyer_first_name"], vente["payout_amount"]) == (None, 2000)
    assert client.get("/api/users/me/sales").json() == [vente]
    assert statut_item(vendeur, chaise) == "vendu"
    assert client.post("/api/in-person-sales", json=corps).status_code == 409

    # Une erreur de saisie se corrige, sans appel à Stripe.
    chemin = f"/api/seller-orders/{vente['id']}/refund"
    assert client.post(chemin, json={"reason": "Erreur"}).status_code == 204
    assert statut_item(vendeur, chaise) == "disponible"
    assert (stripe.remboursements, stripe.virements) == ({}, {})
    assert client.post("/api/in-person-sales", json=corps).status_code == 201


def test_vente_sur_place_refusee(
    connecter: Connecter, vendeur: Vendeur, creer_item: CreerItem
) -> None:
    client, inscription = vendeur
    chaise = creer_item(client, inscription)
    ligne = {"item_id": chaise["id"], "price": 100}
    autre = {"item_id": creer_item(connecter("Bob"))["id"], "price": 100}

    def vendre(*items: Json) -> int:
        corps = {"participation_id": inscription["id"], "items": items}
        code: int = client.post("/api/in-person-sales", json=corps).status_code
        return code

    assert vendre() == 422
    assert vendre(ligne, ligne) == 422
    # L'item d'un autre vendeur fait échouer toute la vente.
    assert vendre(ligne, autre) == 409
    assert statut_item(vendeur, chaise) == "disponible"


def test_acheteurs_simultanes(
    engine: Engine,
    connecter: Connecter,
    vendeur: Vendeur,
    creer_item: CreerItem,
    stripe: Any,
) -> None:
    if engine.dialect.name == "sqlite":
        pytest.skip("SQLite en mémoire n'a qu'une connexion")
    items = [creer_item(*vendeur) for _ in range(3)]
    acheteurs = [connecter(f"Client{n}") for n in range(4)]
    for n, client in enumerate(acheteurs):
        # Ordres différents, pour provoquer un interblocage s'il est possible.
        for item in items if n % 2 else reversed(items):
            client.put(f"/api/cart/items/{item['id']}")

    with ThreadPoolExecutor(len(acheteurs)) as executeur:
        codes = list(
            executeur.map(
                lambda client: client.post("/api/cart/checkout").status_code, acheteurs
            )
        )

    assert sorted(codes) == [200, 409, 409, 409]
