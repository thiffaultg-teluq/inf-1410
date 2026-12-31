"""Le format des préfixes est imposé par la base elle-même."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ventes_de_garage_api.models import Region, RegionPostalCodePrefix


@pytest.fixture
def region_id(session: Session) -> int:
    region = Region(name="Salaberry-de-Valleyfield")
    session.add(region)
    session.flush()
    return region.id


def test_prefixe_valide(session: Session, region_id: int) -> None:
    session.add(RegionPostalCodePrefix(prefix="J6S", region_id=region_id))
    session.flush()


@pytest.mark.parametrize(
    "prefixe", ["j6s", "J6s", "J6", "J6S0", "JJS", "66S", "J66", "É6S", "J6É"]
)
def test_prefixe_invalide(session: Session, region_id: int, prefixe: str) -> None:
    session.add(RegionPostalCodePrefix(prefix=prefixe, region_id=region_id))

    with pytest.raises(IntegrityError, match="prefix_format"):
        session.flush()
