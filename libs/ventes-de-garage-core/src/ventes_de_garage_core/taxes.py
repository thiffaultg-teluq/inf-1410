"""Taxes de vente du Québec et frais. Tous les montants sont en cents."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

# En millièmes de pour cent, pour calculer sans nombres à virgule flottante.
GST_RATE = 5_000  # TPS : 5 %
QST_RATE = 9_975  # TVQ : 9,975 %
_DIVISOR = 100_000


@dataclass(frozen=True)
class TaxedAmount:
    subtotal: int
    gst: int
    qst: int

    @property
    def total(self) -> int:
        return self.subtotal + self.gst + self.qst


def add_taxes(subtotal: int) -> TaxedAmount:
    """Calcule la TPS et la TVQ, chacune sur le sous-total, arrondies au cent près."""
    if subtotal < 0:
        raise ValueError("Le montant ne peut pas être négatif.")
    return TaxedAmount(
        subtotal=subtotal,
        gst=_percentage(subtotal, GST_RATE),
        qst=_percentage(subtotal, QST_RATE),
    )


def percentage_fee(amount: int, percent: Decimal) -> int:
    """Calcule des frais en pourcentage d'un montant, arrondis au cent près."""
    fee = Decimal(amount) * percent / 100
    return int(fee.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _percentage(amount: int, rate: int) -> int:
    # L'ajout de la moitié du diviseur arrondit un demi-cent vers le haut.
    return (amount * rate + _DIVISOR // 2) // _DIVISOR
