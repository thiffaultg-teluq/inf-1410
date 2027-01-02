from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Json = dict[str, Any]
Connecter = Callable[[str], TestClient]
CreerItem = Callable[..., Json]
Vendeur = tuple[TestClient, Json]


@pytest.fixture
def acheteur(connecter: Connecter) -> TestClient:
    return connecter("Alice")


def contenu(panier: Json) -> list[tuple[str, bool]]:
    return [(ligne["item"]["title"], ligne["available"]) for ligne in panier["items"]]


def test_ajouter_et_retirer(
    acheteur: TestClient, vendeur: Vendeur, creer_item: CreerItem
) -> None:
    chaise = creer_item(*vendeur, title="Chaise", price=2500)
    lampe = creer_item(*vendeur, title="Lampe", price=1000)
    assert acheteur.get("/api/cart").json() == {"items": [], "subtotal": 0}

    acheteur.put(f"/api/cart/items/{chaise['id']}")
    # Ajouter deux fois le même item ne change rien.
    acheteur.put(f"/api/cart/items/{chaise['id']}")
    panier = acheteur.put(f"/api/cart/items/{lampe['id']}").json()

    assert contenu(panier) == [("Chaise", True), ("Lampe", True)]
    assert panier["subtotal"] == 3500
    assert acheteur.get("/api/cart").json() == panier

    panier = acheteur.delete(f"/api/cart/items/{chaise['id']}").json()
    assert contenu(panier) == [("Lampe", True)]
    assert acheteur.delete("/api/cart").json() == {"items": [], "subtotal": 0}


def test_item_devenu_indisponible(
    acheteur: TestClient, vendeur: Vendeur, creer_item: CreerItem
) -> None:
    chaise = creer_item(*vendeur, title="Chaise")
    acheteur.put(f"/api/cart/items/{chaise['id']}")

    vendeur[0].put(f"/api/items/{chaise['id']}/status", json={"status": "retiré"})

    panier = acheteur.get("/api/cart").json()
    assert contenu(panier) == [("Chaise", False)]
    assert panier["subtotal"] == 0


def test_items_refuses(
    acheteur: TestClient, vendeur: Vendeur, creer_item: CreerItem
) -> None:
    vendeur_client, inscription = vendeur
    sur_place = creer_item(vendeur_client, inscription, sale_mode="in_person")
    pas_offert = creer_item(vendeur_client)
    offert = creer_item(vendeur_client, inscription)

    for item_id in (sur_place["id"], pas_offert["id"], 999):
        assert acheteur.put(f"/api/cart/items/{item_id}").status_code == 404
    assert vendeur_client.put(f"/api/cart/items/{offert['id']}").status_code == 409


def test_panier_prive(
    client: TestClient,
    acheteur: TestClient,
    connecter: Connecter,
    vendeur: Vendeur,
    creer_item: CreerItem,
) -> None:
    acheteur.put(f"/api/cart/items/{creer_item(*vendeur)['id']}")

    assert client.get("/api/cart").status_code == 401
    assert connecter("Eve").get("/api/cart").json()["items"] == []
