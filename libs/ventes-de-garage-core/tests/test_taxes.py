from decimal import Decimal

import pytest
from ventes_de_garage_core.taxes import add_taxes, percentage_fee


@pytest.mark.parametrize(
    ("sous_total", "tps", "tvq", "total"),
    [
        (0, 0, 0, 0),
        (1500, 75, 150, 1725),  # TVQ : 149,625
        (5000, 250, 499, 5749),  # TVQ : 498,75
        (10, 1, 1, 12),  # TPS : 0,5, arrondie vers le haut
        (9, 0, 1, 10),  # TPS : 0,45
    ],
)
def test_taxes(sous_total: int, tps: int, tvq: int, total: int) -> None:
    montant = add_taxes(sous_total)

    assert (montant.gst, montant.qst, montant.total) == (tps, tvq, total)


def test_montant_negatif() -> None:
    with pytest.raises(ValueError, match="négatif"):
        add_taxes(-1)


@pytest.mark.parametrize(
    ("montant", "pourcentage", "frais"),
    [(2500, "0", 0), (2500, "10", 250), (250, "2.5", 6), (50, "5", 3)],
)
def test_frais_en_pourcentage(montant: int, pourcentage: str, frais: int) -> None:
    assert percentage_fee(montant, Decimal(pourcentage)) == frais
