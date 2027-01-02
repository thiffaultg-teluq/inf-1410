"""Codes postaux canadiens."""

import re

# Lettre-chiffre-lettre, espace facultative, chiffre-lettre-chiffre.
_POSTAL_CODE = re.compile(r"([A-Za-z][0-9][A-Za-z]) ?([0-9][A-Za-z][0-9])")


def normalize_postal_code(postal_code: str) -> str:
    """Retourne le code postal en majuscules et sans espace (ex. J6S0A0).

    Seul le format est vérifié, pas l'existence du code postal.
    Lève ValueError si le code postal est invalide.
    """
    match = _POSTAL_CODE.fullmatch(postal_code.strip())
    if match is None:
        raise ValueError("Code postal invalide : le format attendu est A1A 1A1.")
    return (match.group(1) + match.group(2)).upper()


def extract_prefix(postal_code: str) -> str:
    """Retourne les trois premiers caractères d'un code postal, en majuscules.

    Lève ValueError si le code postal est invalide (voir normalize_postal_code).
    """
    return normalize_postal_code(postal_code)[:3]
