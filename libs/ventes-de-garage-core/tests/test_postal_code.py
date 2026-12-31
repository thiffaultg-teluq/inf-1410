import pytest
from ventes_de_garage_core.postal_code import extract_prefix


@pytest.mark.parametrize(
    ("code_postal", "prefixe"),
    [
        ("J6S 0A0", "J6S"),
        ("J6S0A0", "J6S"),
        ("j6s 0a0", "J6S"),
        (" J6S 0A0 ", "J6S"),
        ("H2X 1Y4", "H2X"),
    ],
)
def test_codes_postaux_valides(code_postal: str, prefixe: str) -> None:
    assert extract_prefix(code_postal) == prefixe


@pytest.mark.parametrize(
    "code_postal",
    [
        "",
        "   ",
        "J6S",  # incomplet
        "12345",
        "J6S 0A0 X",  # trop long
        "J6S-0A0",
        "J 6S0A0",  # espace au mauvais endroit
        "JJS 0A0",  # bonne longueur, mauvais format
    ],
)
def test_codes_postaux_invalides(code_postal: str) -> None:
    with pytest.raises(ValueError, match="Code postal invalide"):
        extract_prefix(code_postal)
