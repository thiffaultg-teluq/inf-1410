import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from ventes_de_garage_api.models import Region, RegionPostalCodePrefix


@pytest.fixture
def valleyfield_id(session: Session) -> int:
    # Une autre région, pour vérifier que la route choisit la bonne.
    beauharnois = Region(name="Beauharnois")
    valleyfield = Region(name="Salaberry-de-Valleyfield")
    session.add_all([beauharnois, valleyfield])
    session.flush()
    session.add_all(
        [
            RegionPostalCodePrefix(prefix="J6N", region_id=beauharnois.id),
            RegionPostalCodePrefix(prefix="J6S", region_id=valleyfield.id),
        ]
    )
    region_id = valleyfield.id
    session.commit()
    return region_id


@pytest.mark.parametrize("code_postal", ["J6S 0A0", "J6S0A0", "j6s 0a0", " J6S 0A0 "])
def test_region_trouvee(
    client: TestClient, valleyfield_id: int, code_postal: str
) -> None:
    response = client.get(f"/api/regions/by-postal-code/{code_postal}")

    assert response.status_code == 200
    assert response.json() == {"id": valleyfield_id, "name": "Salaberry-de-Valleyfield"}


@pytest.mark.usefixtures("valleyfield_id")
def test_code_postal_non_couvert(client: TestClient) -> None:
    response = client.get("/api/regions/by-postal-code/H2X 1Y4")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Aucune région ne couvre les codes postaux en H2X."
    }


@pytest.mark.usefixtures("valleyfield_id")
@pytest.mark.parametrize("code_postal", ["J6S", "12345", "J6S 0A0 X"])
def test_code_postal_invalide(client: TestClient, code_postal: str) -> None:
    response = client.get(f"/api/regions/by-postal-code/{code_postal}")

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Code postal invalide : le format attendu est A1A 1A1."
    }
