"""Propriétés des taxes et des frais, vérifiées sur des montants générés."""

from decimal import Decimal

from hypothesis import given
from hypothesis.strategies import decimals, integers
from ventes_de_garage_core.taxes import add_taxes, percentage_fee

# En cents : jusqu'à 10 millions de dollars.
montants = integers(min_value=0, max_value=1_000_000_000)
pourcentages = decimals(min_value=0, max_value=100, places=2)


@given(sous_total=montants)
def test_total_moins_les_taxes_redonne_le_sous_total(sous_total: int) -> None:
    montant = add_taxes(sous_total)

    assert montant.total >= sous_total
    assert montant.total - montant.gst - montant.qst == sous_total


@given(a=montants, b=montants)
def test_taxes_ne_diminuent_pas_quand_le_montant_augmente(a: int, b: int) -> None:
    petit, grand = add_taxes(min(a, b)), add_taxes(max(a, b))

    assert petit.gst <= grand.gst
    assert petit.qst <= grand.qst


@given(sous_total=montants)
def test_taxes_arrondies_a_un_demi_cent_pres(sous_total: int) -> None:
    montant = add_taxes(sous_total)

    demi_cent = Decimal("0.5")
    assert abs(montant.gst - sous_total * Decimal("0.05")) <= demi_cent
    assert abs(montant.qst - sous_total * Decimal("0.09975")) <= demi_cent


@given(montant=montants, pourcentage=pourcentages)
def test_frais_entre_zero_et_le_montant(montant: int, pourcentage: Decimal) -> None:
    assert 0 <= percentage_fee(montant, pourcentage) <= montant
