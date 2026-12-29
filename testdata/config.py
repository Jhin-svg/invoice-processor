"""Settings and small helpers shared by the generator."""

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

SEED = 2026  # same seed, same invoices
VAT_RATE = Decimal("0.10")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ORIGINAL = DATA / "original"
FONTS = ROOT / "assets" / "fonts"
SETS = ("practice", "final")


def money(value):
    """Round to 3 places (1 dinar = 1000 fils). Decimal, because float loses fils."""
    return Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
