from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from ventes_de_garage_api.models import GarageSale, GarageSaleStatus, Region


@pytest.fixture
def region_ids(session: Session) -> dict[str, int]:
    regions = [Region(name=nom) for nom in ("Valleyfield", "Beauharnois", "Vaudreuil")]
    statuts = {
        nom: GarageSaleStatus(name=nom)
        for nom in ("brouillon", "ouvert aux inscriptions", "annulé")
    }
    session.add_all([*regions, *statuts.values()])
    session.flush()
    ids = {region.name: region.id for region in regions}
    # Mois décroissants : l'ordre d'insertion diffère de l'ordre attendu.
    for region, titre, statut, mois in (
        ("Valleyfield", "Automne", "ouvert aux inscriptions", 9),
        ("Valleyfield", "Été", "annulé", 7),
        ("Valleyfield", "Printemps", "ouvert aux inscriptions", 5),
        ("Valleyfield", "Secrète", "brouillon", 4),
        ("Beauharnois", "Ailleurs", "ouvert aux inscriptions", 6),
    ):
        session.add(
            GarageSale(
                region_id=ids[region],
                title=titre,
                garage_sale_status_id=statuts[statut].id,
                registration_fee=1500,
                merchant_registration_fee=5000,
                date_start=datetime(2027, mois, 15, 12, tzinfo=UTC),
                date_end=datetime(2027, mois, 16, 21, tzinfo=UTC),
            )
        )
    session.commit()
    return ids


def test_ventes_de_la_region_sans_brouillons_par_date(
    client: TestClient, region_ids: dict[str, int]
) -> None:
    response = client.get(f"/api/regions/{region_ids['Valleyfield']}/garage-sales")

    assert response.status_code == 200
    ventes = response.json()
    assert [(vente["title"], vente["status"]) for vente in ventes] == [
        ("Printemps", "ouvert aux inscriptions"),
        ("Été", "annulé"),
        ("Automne", "ouvert aux inscriptions"),
    ]
    assert set(ventes[0]) == {
        "id",
        "region_id",
        "title",
        "status",
        "registration_fee",
        "merchant_registration_fee",
        "date_start",
        "date_end",
    }
    assert ventes[0]["registration_fee"] == 1500
    # SQLite ne conserve pas le fuseau horaire : on ignore la fin.
    assert ventes[0]["date_start"].startswith("2027-05-15T12:00:00")


def test_region_sans_vente(client: TestClient, region_ids: dict[str, int]) -> None:
    response = client.get(f"/api/regions/{region_ids['Vaudreuil']}/garage-sales")

    assert response.status_code == 200
    assert response.json() == []


def test_region_inexistante(client: TestClient) -> None:
    response = client.get("/api/regions/999/garage-sales")

    assert response.status_code == 404
    assert response.json() == {"detail": "Cette région n'existe pas."}
