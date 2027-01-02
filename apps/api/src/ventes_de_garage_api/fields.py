"""Types de champs partagés par les modèles Pydantic des routes."""

from datetime import UTC
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, Field, StringConstraints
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
