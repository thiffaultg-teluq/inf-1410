from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from ventes_de_garage_api.models import (
    Item,
    ItemStatus,
    ItemStatusName,
    Keyword,
    Participation,
    ParticipationStatus,
    RegistrationStatusName,
)
from ventes_de_garage_api.references import reference_id

Json = dict[str, Any]
Connecter = Callable[[str], TestClient]
CreerVente = Callable[..., Json]
CreerItem = Callable[..., Json]
Vendeur = tuple[TestClient, Json]


def titres(client: TestClient, **filtres: Any) -> list[str]:
    response = client.get("/api/items", params=filtres)
    assert response.status_code == 200, response.text
    return sorted(item["title"] for item in response.json())


def test_categories(client: TestClient) -> None:
    categories = client.get("/api/categories").json()

    assert {"id": 6, "name": "Meubles"} in categories


def test_creer_un_item(vendeur: Vendeur, creer_item: CreerItem) -> None:
    client, _ = vendeur
    photos = ["https://img.example.com/b.jpg", "https://img.example.com/a.jpg"]

    item = creer_item(client, photos=photos, keywords=["Bois", " bois ", "Antique"])

    assert item["status"] == "disponible"
    assert item["category"] == {"id": 6, "name": "Meubles"}
    assert item["photos"] == photos
    assert item["keywords"] == ["antique", "bois"]
    assert client.get("/api/users/me/items").json() == [item]


def test_modifier_remplace_photos_et_mots_cles(
    vendeur: Vendeur, creer_item: CreerItem, session: Session
) -> None:
    client, _ = vendeur
    item = creer_item(
        client, photos=["https://img.example.com/a.jpg"], keywords=["bois", "antique"]
    )
    nouveau = {
        "category_id": 1,
        "title": "Théière",
        "price": 500,
        "condition": "usé",
        "sale_mode": "in_person",
        "keywords": ["bois", "thé"],
    }

    response = client.put(f"/api/items/{item['id']}", json=nouveau)

    assert response.status_code == 200
    modifie = response.json()
    assert (modifie["title"], modifie["photos"]) == ("Théière", [])
    assert modifie["keywords"] == ["bois", "thé"]
    # « bois » est réutilisé.
    assert session.scalar(select(func.count()).select_from(Keyword)) == 3


@pytest.mark.parametrize(
    "champs",
    [
        {"category_id": 999},
        {"price": -1},
        {"condition": "cassé"},
        {"photos": ["http://img.example.com/a.jpg"]},
        {"photos": ["javascript:alert(1)"]},
        {"title": "x" * 151},
    ],
)
def test_item_invalide(connecter: Connecter, champs: Json) -> None:
    item = {
        "category_id": 1,
        "title": "Théière",
        "price": 500,
        "condition": "bon",
        "sale_mode": "online",
    }

    assert connecter("Bob").post("/api/items", json=item | champs).status_code == 422


def test_item_public_une_fois_offert(
    client: TestClient, vendeur: Vendeur, creer_item: CreerItem
) -> None:
    vendeur_client, inscription = vendeur
    item = creer_item(vendeur_client)
    url = f"/api/items/{item['id']}"
    assert client.get(url).status_code == 404
    assert titres(client) == []

    offert = vendeur_client.put(f"{url}/participations/{inscription['id']}").json()

    assert offert["participation_ids"] == [inscription["id"]]
    assert client.get(url).json() == offert
    assert client.get("/api/items").json() == [offert]

    vendeur_client.delete(f"{url}/participations/{inscription['id']}")
    assert client.get(url).status_code == 404


def test_inscription_en_attente_invisible_du_public(
    client: TestClient, connecter: Connecter, creer_vente: CreerVente, creer_item: Any
) -> None:
    bob = connecter("Bob")
    inscription = bob.post(
        f"/api/garage-sales/{creer_vente()['id']}/participations",
        json={
            "address": "1, rue A",
            "postal_code": "J6S1A1",
            "hour_opening": "08:00",
            "hour_closing": "16:00",
        },
    ).json()

    item = creer_item(bob, inscription)

    # Le vendeur peut préparer ses items avant de payer.
    assert item["participation_ids"] == [inscription["id"]]
    assert client.get(f"/api/items/{item['id']}").status_code == 404


def test_retirer_puis_remettre_en_vente(
    client: TestClient, vendeur: Vendeur, creer_item: CreerItem
) -> None:
    vendeur_client, inscription = vendeur
    url = f"/api/items/{creer_item(vendeur_client, inscription)['id']}"

    vendeur_client.put(f"{url}/status", json={"status": "retiré"})
    assert client.get(url).status_code == 404
    assert titres(client) == []

    vendeur_client.put(f"{url}/status", json={"status": "disponible"})
    assert client.get(url).status_code == 200

    response = vendeur_client.put(f"{url}/status", json={"status": "vendu"})
    assert response.status_code == 422


def test_recherche(
    client: TestClient, vendeur: Vendeur, creer_vente: CreerVente, creer_item: CreerItem
) -> None:
    vendeur_client, inscription = vendeur
    creer_item(vendeur_client, inscription, title="Chaise", keywords=["bois"])
    creer_item(
        vendeur_client,
        inscription,
        title="Lampe 100% laiton",
        description="Vient d'une CHAISE longue",
        price=9000,
        category_id=2,
        sale_mode="in_person",
    )
    autre_vente = creer_vente()

    assert titres(client, q="chaise") == ["Chaise", "Lampe 100% laiton"]
    assert titres(client, q="BOIS") == ["Chaise"]
    # « % » est cherché tel quel.
    assert titres(client, q="100%") == ["Lampe 100% laiton"]
    assert titres(client, q="%") == ["Lampe 100% laiton"]
    assert titres(client, category_id=2) == ["Lampe 100% laiton"]
    assert titres(client, sale_mode="online") == ["Chaise"]
    assert titres(client, max_price=2500) == ["Chaise"]
    assert titres(client, min_price=2501) == ["Lampe 100% laiton"]
    assert len(titres(client, garage_sale_id=inscription["garage_sale_id"])) == 2
    assert titres(client, garage_sale_id=autre_vente["id"]) == []
    assert len(titres(client, region_id=autre_vente["region_id"])) == 2
    assert titres(client, region_id=999) == []
    assert titres(client, participation_id=999) == []
    assert titres(client, limit=1) == ["Lampe 100% laiton"]
    assert titres(client, limit=1, offset=1) == ["Chaise"]


def test_item_vendu_fige(
    client: TestClient, vendeur: Vendeur, creer_item: CreerItem, session: Session
) -> None:
    vendeur_client, inscription = vendeur
    item = creer_item(vendeur_client, inscription)
    session.execute(
        update(Item).values(
            item_status_id=reference_id(session, ItemStatus, ItemStatusName.SOLD)
        )
    )
    session.commit()
    url = f"/api/items/{item['id']}"
    lien = f"{url}/participations/{inscription['id']}"

    assert (
        vendeur_client.put(f"{url}/status", json={"status": "retiré"}).status_code
        == 409
    )
    assert vendeur_client.delete(lien).status_code == 409
    assert titres(client) == []
    assert client.get(url).json()["status"] == "vendu"


def test_item_d_un_autre(
    connecter: Connecter, vendeur: Vendeur, creer_item: CreerItem
) -> None:
    vendeur_client, inscription = vendeur
    item = creer_item(vendeur_client)
    eve = connecter("Eve")
    item_eve = creer_item(eve)

    response = eve.put(f"/api/items/{item['id']}/status", json={"status": "retiré"})
    assert response.status_code == 404
    # Eve ne peut pas offrir son item chez un autre vendeur.
    response = eve.put(
        f"/api/items/{item_eve['id']}/participations/{inscription['id']}"
    )
    assert response.status_code == 404


def test_offrir_dans_une_inscription_refusee(
    vendeur: Vendeur, creer_item: CreerItem, session: Session
) -> None:
    client, inscription = vendeur
    item = creer_item(client)
    session.execute(
        update(Participation).values(
            participation_status_id=reference_id(
                session, ParticipationStatus, RegistrationStatusName.REFUSED
            )
        )
    )
    session.commit()

    response = client.put(f"/api/items/{item['id']}/participations/{inscription['id']}")

    assert response.status_code == 409
