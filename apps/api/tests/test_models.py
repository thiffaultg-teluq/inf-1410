from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatus,
    Region,
    RegionPostalCodePrefix,
)


def test_enregistrer_une_vente_de_garage(session: Session) -> None:
    region = Region(name="Salaberry-de-Valleyfield")
    statut = GarageSaleStatus(name="brouillon")
    session.add_all([region, statut])
    session.flush()
    vente = GarageSale(
        region_id=region.id,
        title="Vente du printemps",
        garage_sale_status_id=statut.id,
        registration_fee=1500,
        merchant_registration_fee=5000,
        date_start=datetime(2027, 5, 15, 12, tzinfo=UTC),
        date_end=datetime(2027, 5, 15, 21, tzinfo=UTC),
    )
    session.add(vente)
    session.commit()
    session.expire_all()

    relue = session.get(GarageSale, vente.id)

    assert relue is not None
    assert relue.title == "Vente du printemps"
    assert relue.region_id == region.id
    assert relue.registration_fee == 1500


def test_un_prefixe_appartient_a_une_seule_region(session: Session) -> None:
    valleyfield = Region(name="Salaberry-de-Valleyfield")
    beauharnois = Region(name="Beauharnois")
    session.add_all([valleyfield, beauharnois])
    session.flush()
    session.add(RegionPostalCodePrefix(prefix="J6S", region_id=valleyfield.id))
    session.flush()
    # Vide la session : le refus doit venir de la base, pas de SQLAlchemy.
    autre_region_id = beauharnois.id
    session.expunge_all()

    session.add(RegionPostalCodePrefix(prefix="J6S", region_id=autre_region_id))

    with pytest.raises(IntegrityError):
        session.flush()
