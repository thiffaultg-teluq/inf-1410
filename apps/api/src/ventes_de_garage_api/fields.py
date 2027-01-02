"""Types de champs partagés par les modèles Pydantic des routes."""

from datetime import UTC
from typing import Annotated

from pydantic import (
    AfterValidator,
    AwareDatetime,
    Field,
    StringConstraints,
    TypeAdapter,
    UrlConstraints,
)
from pydantic_core import Url
from ventes_de_garage_core.postal_code import normalize_postal_code

# Montant en cents. Le maximum (100 000 $) évite de dépasser un INTEGER.
Cents = Annotated[int, Field(ge=0, le=10_000_000)]

# Date avec un fuseau horaire (obligatoire), convertie en UTC comme dans la base.
UtcDate = Annotated[AwareDatetime, AfterValidator(lambda date: date.astimezone(UTC))]

# Enregistré en majuscules et sans espace (ex. J6S0A0).
PostalCode = Annotated[str, Field(max_length=16), AfterValidator(normalize_postal_code)]

LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]

# Texte d'une ligne, qui correspond à un VARCHAR(96).
ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=96)
]


def _check_url(schemes: list[str], max_length: int) -> AfterValidator:
    adapter: TypeAdapter[Url] = TypeAdapter(
        Annotated[Url, UrlConstraints(allowed_schemes=schemes, host_required=True)]
    )

    def check(value: str) -> str:
        url = str(adapter.validate_python(value))
        # Vérifié à la fin : encoder les accents peut allonger l'adresse.
        if len(url) > max_length:
            raise ValueError(f"L'adresse dépasse {max_length} caractères.")
        return url

    return AfterValidator(check)


# Les images sont stockées à l'externe : l'API conserve seulement leur adresse.
ImageUrl = Annotated[str, _check_url(["https"], 500)]
WebsiteUrl = Annotated[str, _check_url(["https", "http"], 255)]
