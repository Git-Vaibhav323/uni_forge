"""Decimal ↔ trade fraction conversion.

Manufacturers publish decimals; trade buyers search fractions. The delivery
format wants the fraction form — `50-1/4 in`, not `50.25 in` — so this module
owns that translation in both directions.

The table is the 1/64 … 63/64 grid the Decimal_Fraction workbook describes,
generated rather than transcribed so there is nothing to typo.
"""

from __future__ import annotations

import re
from fractions import Fraction

# Anything finer than 1/64 is not a trade fraction; below this a decimal
# rounds to the nearest 64th rather than inventing precision.
DENOMINATOR = 64

# Published decimals carry the rounding of whoever printed them (0.313 for
# 5/16 = 0.3125). Accept that much drift before calling it a non-fraction.
TOLERANCE = 0.001


def _build_table() -> dict[str, str]:
    """`{"0.5": "1/2", "0.015625": "1/64", …}` — exact decimals only."""
    table: dict[str, str] = {}
    for numerator in range(1, DENOMINATOR):
        frac = Fraction(numerator, DENOMINATOR)
        decimal = numerator / DENOMINATOR
        table[f"{decimal:.6f}".rstrip("0")] = f"{frac.numerator}/{frac.denominator}"
    return table


DECIMAL_TO_FRACTION: dict[str, str] = _build_table()


def to_trade_fraction(value: float | str) -> str | None:
    """`0.5 → "1/2"`, `50.25 → "50-1/4"`, `12.0 → "12"`.

    Returns None when the value is not a number, or lands between 64ths by
    more than the published-rounding tolerance.
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    sign = "-" if number < 0 else ""
    number = abs(number)
    whole = int(number)
    remainder = number - whole

    if remainder < TOLERANCE:
        return f"{sign}{whole}"

    sixty_fourths = round(remainder * DENOMINATOR)
    if sixty_fourths == 0 or sixty_fourths >= DENOMINATOR:
        # Rounds away to a whole number at 64th resolution.
        return f"{sign}{whole + (1 if sixty_fourths else 0)}"

    if abs(remainder - sixty_fourths / DENOMINATOR) > TOLERANCE:
        return None

    frac = Fraction(sixty_fourths, DENOMINATOR)
    fraction_text = f"{frac.numerator}/{frac.denominator}"
    if whole == 0:
        return f"{sign}{fraction_text}"
    # Trade style hyphenates the whole part: 50-1/4, never 50 1/4.
    return f"{sign}{whole}-{fraction_text}"


_FRACTION_RE = re.compile(
    r"^\s*(?P<sign>-)?(?:(?P<whole>\d+)\s*[-\s]\s*)?(?P<num>\d+)\s*/\s*(?P<den>\d+)\s*$"
)


def from_trade_fraction(text: str) -> float | None:
    """`"50-1/4" → 50.25`. Returns None when the text is not a fraction."""
    if not text:
        return None
    match = _FRACTION_RE.match(text)
    if match is None:
        try:
            return float(text.strip())
        except (TypeError, ValueError):
            return None

    denominator = int(match.group("den"))
    if denominator == 0:
        return None
    whole = int(match.group("whole") or 0)
    value = whole + int(match.group("num")) / denominator
    return -value if match.group("sign") else value


def normalize_fraction_text(text: str) -> str:
    """Rewrite any fraction-ish number in a string to trade style.

    `"1/2x18"` keeps its fraction; `"50.25"` becomes `"50-1/4"`. Non-numeric
    text passes through untouched.
    """
    if not text:
        return text

    def _replace(match: re.Match[str]) -> str:
        converted = to_trade_fraction(match.group(0))
        return converted if converted is not None else match.group(0)

    # Only bare decimals — an existing fraction is already in trade form.
    return re.sub(r"\d+\.\d+", _replace, text)
