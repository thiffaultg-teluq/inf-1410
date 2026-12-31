"""Données fictives pour le développement local (jamais en production).

Lancer après les migrations, depuis la racine du dépôt :
    uv run python -m ventes_de_garage_api.seed

Le script peut être relancé : il ajoute seulement ce qui manque.
"""

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from ventes_de_garage_api.db import SessionLocal, engine
from ventes_de_garage_api.models import (
    GarageSale,
    GarageSaleStatus,
    Region,
    RegionPostalCodePrefix,
)

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
TIMEZONE = ZoneInfo("America/Toronto")

REGIONS = {
    "Salaberry-de-Valleyfield": ["J6S", "J6T"],
    "Beauharnois": ["J6N"],
    # Volontairement sans vente, pour voir l'affichage d'une liste vide.
    "Vaudreuil-Dorion": ["J7V"],
}


@dataclass(frozen=True)
class SaleSeed:
    region: str
    title: str
    status: str
    # Relatif à aujourd'hui, pour que les données restent plausibles.
    starts_in_days: int
    duration_days: int = 2


SALES = [
    SaleSeed("Salaberry-de-Valleyfield", "Grande vente du centre-ville", "en cours", 0),
    SaleSeed(
        "Salaberry-de-Valleyfield",
        "Vente de garage des quartiers",
        "ouvert aux inscriptions",
        30,
    ),
    SaleSeed("Salaberry-de-Valleyfield", "Vente de l'an prochain", "brouillon", 365),
    SaleSeed("Salaberry-de-Valleyfield", "Vente d'automne", "terminé", -60),
    SaleSeed("Beauharnois", "Vente du bord de l'eau", "ouvert aux inscriptions", 45),
    SaleSeed("Beauharnois", "Vente du parc", "annulé", 20, duration_days=1),
]


def seed(session: Session) -> None:
    """Ajoute les données manquantes, sans modifier celles qui existent."""
    statuses = {
        status.name: status.id for status in session.scalars(select(GarageSaleStatus))
    }
    region_ids = {name: _get_or_add_region(session, name) for name in REGIONS}

    for name, prefixes in REGIONS.items():
        for prefix in prefixes:
            if session.get(RegionPostalCodePrefix, prefix) is None:
                session.add(
                    RegionPostalCodePrefix(prefix=prefix, region_id=region_ids[name])
                )

    today = datetime.now(TIMEZONE).date()
    for sale in SALES:
        region_id = region_ids[sale.region]
        exists = session.scalar(
            select(GarageSale.id)
            .where(GarageSale.region_id == region_id, GarageSale.title == sale.title)
            .limit(1)
        )
        if exists is not None:
            continue
        first_day = today + timedelta(days=sale.starts_in_days)
        last_day = first_day + timedelta(days=sale.duration_days - 1)
        session.add(
            GarageSale(
                region_id=region_id,
                title=sale.title,
                garage_sale_status_id=statuses[sale.status],
                registration_fee=1500,
                merchant_registration_fee=5000,
                date_start=datetime.combine(first_day, time(8), TIMEZONE),
                date_end=datetime.combine(last_day, time(17), TIMEZONE),
            )
        )
    session.commit()


def _get_or_add_region(session: Session, name: str) -> int:
    region = session.scalar(select(Region).where(Region.name == name).limit(1))
    if region is None:
        region = Region(name=name)
        session.add(region)
        session.flush()
    return region.id


def main() -> None:
    if engine.url.host not in LOCAL_HOSTS:
        raise SystemExit(
            f"Refusé : la base ({engine.url.host}) n'est pas locale. "
            "Ces données fictives servent seulement au développement."
        )
    with SessionLocal() as session:
        seed(session)
    print("Données de développement en place.")


if __name__ == "__main__":
    main()
