import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from ventes_de_garage_api import seed as seed_module
from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatus,
    Region,
    RegionPostalCodePrefix,
)
from ventes_de_garage_api.seed import SALES, main, seed


@pytest.fixture(autouse=True)
def statuts(session: Session) -> None:
    # Ajoutés par la migration dans une vraie base.
    noms = ["brouillon", "ouvert aux inscriptions", "en cours", "terminé", "annulé"]
    session.add_all([GarageSaleStatus(name=nom) for nom in noms])
    session.commit()


def compter(session: Session) -> list[int | None]:
    return [
        session.scalar(select(func.count()).select_from(table))
        for table in (Region, RegionPostalCodePrefix, GarageSale)
    ]


def test_relancer_ne_cree_pas_de_doublons(session: Session) -> None:
    seed(session)
    seed(session)

    assert compter(session) == [3, 4, len(SALES)]


def test_conserve_les_donnees_existantes(session: Session) -> None:
    region = Region(name="Ma région")
    session.add(region)
    session.flush()
    session.add(RegionPostalCodePrefix(prefix="J6S", region_id=region.id))
    session.commit()

    seed(session)

    prefixe = session.get(RegionPostalCodePrefix, "J6S")
    assert prefixe is not None
    assert prefixe.region_id == region.id


def test_refuse_une_base_distante(monkeypatch: pytest.MonkeyPatch) -> None:
    distante = create_engine("postgresql+psycopg://u:p@db.example.com/ventes")
    monkeypatch.setattr(seed_module, "engine", distante)

    with pytest.raises(SystemExit, match="n'est pas locale"):
        main()
