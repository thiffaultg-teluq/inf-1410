from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Json = dict[str, Any]
Connecter = Callable[[str], TestClient]
CreerVente = Callable[..., Json]

COMMERCE: Json = {
    "merchant_type_id": 2,
    "name": "Café du coin",
    "address": "1, rue Victoria",
    "postal_code": "J6S 2B2",
    "website": "https://cafe.example.com/",
}


@pytest.fixture
def marchand(connecter: Connecter) -> tuple[TestClient, Json]:
    client = connecter("Zoe")
    response = client.post("/api/merchants", json=COMMERCE)
    assert response.status_code == 201, response.text
    return client, response.json()


def inscrire(client: TestClient, commerce: Json, vente: Json) -> Json:
    response = client.post(
        f"/api/garage-sales/{vente['id']}/merchant-participations",
        json={"merchant_id": commerce["id"], "message": "Bienvenue!"},
    )
    assert response.status_code == 201, response.text
    resultat: Json = response.json()
    return resultat


def test_types_de_commerces(client: TestClient) -> None:
    assert {"id": 2, "name": "café"} in client.get("/api/merchant-types").json()


def test_creer_un_commerce_donne_le_role(marchand: tuple[TestClient, Json]) -> None:
    client, commerce = marchand
    # Un deuxième commerce ne duplique pas le rôle.
    client.post("/api/merchants", json=COMMERCE | {"name": "Deuxième"})

    assert commerce["merchant_type"] == {"id": 2, "name": "café"}
    assert commerce["postal_code"] == "J6S2B2"
    assert commerce["logo_url"] is None
    roles = client.get("/api/users/me/roles").json()
    assert [role["role_code"] for role in roles] == ["merchant"]
    noms = [
        commerce["name"] for commerce in client.get("/api/users/me/merchants").json()
    ]
    assert noms == ["Café du coin", "Deuxième"]


def test_modifier_son_commerce(
    marchand: tuple[TestClient, Json], connecter: Connecter
) -> None:
    client, commerce = marchand
    url = f"/api/merchants/{commerce['id']}"
    nouveau = COMMERCE | {"name": "Café central"}

    assert client.put(url, json=nouveau).json() == commerce | {"name": "Café central"}
    assert connecter("Eve").put(url, json=nouveau).status_code == 404


@pytest.mark.parametrize(
    "champs",
    [
        {"merchant_type_id": 999},
        {"website": "javascript:alert(1)"},
        {"website": "https://example.com/" + "é" * 200},
        {"postal_code": "J6S"},
    ],
    ids=["type", "site dangereux", "site trop long une fois encodé", "code postal"],
)
def test_commerce_invalide(connecter: Connecter, champs: Json) -> None:
    response = connecter("Zoe").post("/api/merchants", json=COMMERCE | champs)

    assert response.status_code == 422


def test_inscription_utilise_les_frais_des_marchands(
    client: TestClient,
    admin: TestClient,
    marchand: tuple[TestClient, Json],
    creer_vente: CreerVente,
) -> None:
    marchand_client, commerce = marchand
    vente = creer_vente()

    inscription = inscrire(marchand_client, commerce, vente)

    assert inscription["status"] == "en attente de paiement"
    assert inscription["fee_total"] == 5749
    url = f"/api/garage-sales/{vente['id']}/merchant-participations"
    assert client.get(url).json() == []
    assert marchand_client.get(f"{url}/all").status_code == 403
    assert admin.get(f"{url}/all").json() == [inscription]
    mes_inscriptions = marchand_client.get("/api/users/me/merchant-participations")
    assert mes_inscriptions.json() == [inscription]


def test_carte_montre_les_marchands_approuves(
    client: TestClient, marchand: tuple[TestClient, Json], creer_vente: CreerVente
) -> None:
    marchand_client, commerce = marchand
    vente = creer_vente(merchant_registration_fee=0)
    inscription = inscrire(marchand_client, commerce, vente)
    banniere = {"banner_url": "https://img.example.com/b.png", "message": "-10 %"}

    response = marchand_client.put(
        f"/api/merchant-participations/{inscription['id']}", json=banniere
    )

    assert response.status_code == 200
    [publique] = client.get(
        f"/api/garage-sales/{vente['id']}/merchant-participations"
    ).json()
    assert publique == {
        "id": inscription["id"],
        "garage_sale_id": vente["id"],
        "merchant": commerce,
        **banniere,
    }


def test_une_seule_inscription_active(
    marchand: tuple[TestClient, Json], creer_vente: CreerVente
) -> None:
    client, commerce = marchand
    vente = creer_vente()
    inscription = inscrire(client, commerce, vente)
    url = f"/api/garage-sales/{vente['id']}/merchant-participations"

    assert client.post(url, json={"merchant_id": commerce["id"]}).status_code == 409

    annuler = f"/api/merchant-participations/{inscription['id']}/cancel"
    assert client.post(annuler).json()["status"] == "annulée"
    assert client.post(annuler).status_code == 409
    inscrire(client, commerce, vente)


def test_inscription_refusee(
    marchand: tuple[TestClient, Json],
    connecter: Connecter,
    creer_vente: CreerVente,
    admin: TestClient,
) -> None:
    client, commerce = marchand
    vente = creer_vente(merchant_registration_fee=0)
    url = f"/api/garage-sales/{vente['id']}/merchant-participations"
    eve = connecter("Eve")
    assert eve.post(url, json={"merchant_id": commerce["id"]}).status_code == 404

    ailleurs = client.post(
        "/api/merchants", json=COMMERCE | {"postal_code": "H2X1Y4"}
    ).json()
    assert client.post(url, json={"merchant_id": ailleurs["id"]}).status_code == 422

    inscription = inscrire(client, commerce, vente)
    lien = f"/api/merchant-participations/{inscription['id']}"
    assert eve.put(lien, json={}).status_code == 404
    assert client.post(f"{lien}/cancel").status_code == 409

    admin.put(f"/api/garage-sales/{vente['id']}/status", json={"status": "annulé"})
    assert client.put(lien, json={}).status_code == 409
    assert client.post(url, json={"merchant_id": commerce["id"]}).status_code == 409
