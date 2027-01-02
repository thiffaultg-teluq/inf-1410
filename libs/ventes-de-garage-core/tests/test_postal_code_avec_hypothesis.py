"""Propriétés des codes postaux, vérifiées sur des codes générés."""

from collections.abc import Callable
from string import ascii_uppercase, digits

from hypothesis import given
from hypothesis.strategies import sampled_from, text, tuples
from ventes_de_garage_core.postal_code import extract_prefix, normalize_postal_code

lettres = sampled_from(ascii_uppercase)
chiffres = sampled_from(digits)
# Forme normalisée : majuscules, sans espace (ex. J6S0A0).
codes_normalises = tuples(lettres, chiffres, lettres, chiffres, lettres, chiffres).map(
    "".join
)
espaces = text(alphabet=" ", max_size=3)


@given(code=codes_normalises)
def test_normaliser_un_code_normalise_ne_change_rien(code: str) -> None:
    assert normalize_postal_code(code) == code


@given(
    code=codes_normalises,
    avant=espaces,
    milieu=sampled_from(["", " "]),
    apres=espaces,
    casse=sampled_from([str.upper, str.lower, str.title]),
)
def test_espaces_et_casse_ne_changent_pas_le_resultat(
    code: str, avant: str, milieu: str, apres: str, casse: Callable[[str], str]
) -> None:
    saisie = avant + casse(code[:3] + milieu + code[3:]) + apres

    assert normalize_postal_code(saisie) == code
    assert extract_prefix(saisie) == code[:3]


@given(saisie=text())
def test_texte_quelconque_refuse_ou_normalise(saisie: str) -> None:
    """Seule une ValueError est permise, peu importe le texte reçu."""
    try:
        code = normalize_postal_code(saisie)
    except ValueError:
        return
    assert normalize_postal_code(code) == code
