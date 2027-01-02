"""Types de champs partagés par les modèles Pydantic des routes."""

from datetime import UTC
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, Field, StringConstraints

# Montant en cents. Le maximum (100 000 $) évite de dépasser un INTEGER.
Cents = Annotated[int, Field(ge=0, le=10_000_000)]

# Date avec un fuseau horaire (obligatoire), convertie en UTC comme dans la base.
UtcDate = Annotated[AwareDatetime, AfterValidator(lambda date: date.astimezone(UTC))]

# Texte d'une ligne, qui correspond à un VARCHAR(96).
ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=96)
]
