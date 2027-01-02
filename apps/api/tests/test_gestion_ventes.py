"""Gestion des régions et des ventes de garage par les responsables."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Connecter = Callable[[str], TestClient]
Json = dict[str, Any]

VENTE: Json = {
    "title": "Vente du printemps",
    "registration_fee": 1500,
    "merchant_registration_fee": 5000,
    "date_start": "2027-05-15T08:00:00-04:00",
    "date_end": "2027-05-16T17:00:00-04:00",
}


@pytest.fixture
def region_id(admin: TestClient) -> int:
    response = admin.post(
        "/api/regions",
        json={"name": "Valleyfield", "postal_code_prefixes": ["j6s", "J6T"]},
    )
    assert response.status_code == 201, response.text
    identifiant: int = response.json()["id"]
    return identifiant


@pytest.fixture
def vente(admin: TestClient, region_id: int) -> Json:
    response = admin.post("/api/garage-sales", json=VENTE | {"region_id": region_id})
    assert response.status_code == 201, response.text
    resultat: Json = response.json()
    return resultat


def changer_statut(client: TestClient, vente: Json, statut: str) -> int:
    return client.put(
        f"/api/garage-sales/{vente['id']}/status", json={"status": statut}
    ).status_code


def test_creer_et_lister_les_regions(client: TestClient, region_id: int) -> None:
    assert client.get("/api/regions").json() == [
        {"id": region_id, "name": "Valleyfield", "postal_code_prefixes": ["J6S", "J6T"]}
    ]


def test_remplacer_les_prefixes(
    client: TestClient, admin: TestClient, region_id: int
) -> None:
    # J6S est conservé, J6T est retiré et J6N est ajouté.
    response = admin.put(
        f"/api/regions/{region_id}",
        json={"name": "Suroît", "postal_code_prefixes": ["J6S", "J6N"]},
    )

    assert response.status_code == 200
    assert client.get("/api/regions").json() == [
        {"id": region_id, "name": "Suroît", "postal_code_prefixes": ["J6N", "J6S"]}
    ]


def test_prefixe_d_une_autre_region(admin: TestClient, region_id: int) -> None:
    autre = {"name": "Autre", "postal_code_prefixes": ["J6S"]}

    assert admin.post("/api/regions", json=autre).status_code == 409
    # La région n'est pas créée à moitié.
    assert len(admin.get("/api/regions").json()) == 1


def test_region_refusee(admin: TestClient, connecter: Connecter) -> None:
    region = {"name": "Autre", "postal_code_prefixes": ["J6S"]}

    assert connecter("Bob").post("/api/regions", json=region).status_code == 403
    assert admin.put("/api/regions/999", json=region).status_code == 404
    invalide = region | {"postal_code_prefixes": ["J66"]}
    assert admin.post("/api/regions", json=invalide).status_code == 422


def test_brouillon_visible_des_responsables_seulement(
    client: TestClient, admin: TestClient, vente: Json
) -> None:
    liste = f"/api/regions/{vente['region_id']}/garage-sales"
    detail = f"/api/garage-sales/{vente['id']}"

    assert vente["status"] == "brouillon"
    assert admin.get(detail).json() == vente
    assert admin.get(liste).json() == [vente]
    assert client.get(detail).status_code == 404
    assert client.get(liste).json() == []

    assert changer_statut(admin, vente, "ouvert aux inscriptions") == 200

    assert client.get(detail).json()["status"] == "ouvert aux inscriptions"


def test_dates_en_utc(vente: Json) -> None:
    assert vente["date_start"] == "2027-05-15T12:00:00Z"


@pytest.mark.parametrize(
    "champs",
    [
        {"date_end": "2027-05-15T08:00:00-04:00"},
        {"date_start": "2027-05-15T08:00:00"},
        {"registration_fee": -1},
        {"region_id": 999},
    ],
    ids=["fin égale au début", "sans fuseau", "frais négatifs", "région inexistante"],
)
def test_vente_invalide(admin: TestClient, region_id: int, champs: Json) -> None:
    response = admin.post(
        "/api/garage-sales", json=VENTE | {"region_id": region_id} | champs
    )

    assert response.status_code == 422


def test_cycle_de_vie(admin: TestClient, vente: Json) -> None:
    assert changer_statut(admin, vente, "en cours") == 409
    for statut in ("ouvert aux inscriptions", "en cours", "terminé"):
        assert changer_statut(admin, vente, statut) == 200

    assert changer_statut(admin, vente, "annulé") == 409
    url = f"/api/garage-sales/{vente['id']}"
    assert admin.put(url, json=VENTE).status_code == 409


def test_modifier_une_vente(admin: TestClient, vente: Json) -> None:
    url = f"/api/garage-sales/{vente['id']}"

    response = admin.put(url, json=VENTE | {"title": "Vente de mai"})

    assert response.status_code == 200
    assert admin.get(url).json() == vente | {"title": "Vente de mai"}


def test_responsable_limite_a_sa_region(
    admin: TestClient, connecter: Connecter, vente: Json
) -> None:
    autre_id = admin.post(
        "/api/regions", json={"name": "Autre", "postal_code_prefixes": []}
    ).json()["id"]
    bob = connecter("Bob")
    url = f"/api/garage-sales/{vente['id']}"
    changer_statut(admin, vente, "ouvert aux inscriptions")
    assert bob.put(url, json=VENTE).status_code == 403

    admin.post(
        f"/api/users/{bob.get('/api/users/me').json()['id']}/roles",
        json={"role_code": "regional_manager", "region_id": vente["region_id"]},
    )

    assert bob.put(url, json=VENTE).status_code == 200
    response = bob.post("/api/garage-sales", json=VENTE | {"region_id": autre_id})
    assert response.status_code == 403
