"""Approved units of measure and how a measurement is written.

Two rules from the Unilog house style drive everything here:

* One approved abbreviation per measurement type — `inches`, `IN.`, `inch`,
  `"` all become `in`.
* Always a space between the number and the unit — `24 in`, never `24in`.

`shared/normalization.py` (Pint) stays the authority on whether two values are
the *same* measurement. This module owns how a measurement is *written*.
"""

from __future__ import annotations

import re

from shared.vocab.fractions import normalize_fraction_text, to_trade_fraction

# Every spelling seen in the input feed → the one approved abbreviation.
# Keys are matched casefolded.
_UOM_ALIASES: dict[str, str] = {
    # length
    "in": "in",
    "in.": "in",
    "inch": "in",
    "inches": "in",
    '"': "in",
    "”": "in",
    "ft": "ft",
    "ft.": "ft",
    "foot": "ft",
    "feet": "ft",
    "'": "ft",
    "’": "ft",
    "yd": "yd",
    "yard": "yd",
    "yards": "yd",
    "mm": "mm",
    "millimeter": "mm",
    "millimetre": "mm",
    "cm": "cm",
    "centimeter": "cm",
    "m": "m",
    "meter": "m",
    "metre": "m",
    # weight
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "oz": "oz",
    "ounce": "oz",
    "kg": "kg",
    "kilogram": "kg",
    "g": "g",
    "gram": "g",
    # electrical
    "v": "V",
    "volt": "V",
    "volts": "V",
    "vac": "V",
    "vdc": "V",
    "a": "A",
    "amp": "A",
    "amps": "A",
    "ampere": "A",
    "amperes": "A",
    "ma": "mA",
    "w": "W",
    "watt": "W",
    "watts": "W",
    "kw": "kW",
    "hp": "HP",
    "horsepower": "HP",
    "ah": "Ah",
    "amp hour": "Ah",
    "amp hours": "Ah",
    "kw-hr": "kW-hr",
    "kwh": "kW-hr",
    "hz": "Hz",
    "hertz": "Hz",
    "ph": "PH",
    "phase": "PH",
    "ohm": "Ohm",
    # pressure
    "psi": "PSI",
    "psig": "PSI",
    "bar": "bar",
    "kpa": "kPa",
    "mpa": "MPa",
    # temperature
    "c": "°C",
    "°c": "°C",
    "degc": "°C",
    "f": "°F",
    "°f": "°F",
    "degf": "°F",
    "k": "K",
    # light
    "lm": "lm",
    "lumen": "lm",
    "lumens": "lm",
    "lx": "lx",
    "cd": "cd",
    "cri": "CRI",
    "cct": "K",
    # sound and speed
    "db": "dB",
    "dba": "dBA",
    "rpm": "RPM",
    "sfpm": "SFPM",
    "fpm": "FPM",
    "cfm": "CFM",
    "gpm": "GPM",
    # counts and packaging
    "pc": "pc",
    "pcs": "pc",
    "piece": "pc",
    "pieces": "pc",
    "pk": "PK",
    "pack": "PK",
    "ea": "EA",
    "each": "EA",
    "box": "BX",
    "bx": "BX",
    "case": "CS",
    "cs": "CS",
    "roll": "RL",
    "rl": "RL",
    "set": "SET",
    "pair": "PR",
    "pr": "PR",
    "bag": "BG",
    "ct": "CT",
    "count": "CT",
    # time
    "hr": "hr",
    "hour": "hr",
    "hours": "hr",
    "min": "min",
    "sec": "sec",
    "yr": "yr",
    "year": "yr",
    "years": "yr",
    # angle
    "deg": "°",
    "degree": "°",
    "degrees": "°",
    # grit
    "grit": "Grit",
}

# Units that attach directly to the number with no space. The house rule is a
# space everywhere else, so this list stays deliberately short.
_TIGHT_UNITS: frozenset[str] = frozenset({"°", "%"})


def canonical_uom(raw: str | None) -> str | None:
    """`'INCHES' → 'in'`. Returns None when the unit is not on the list."""
    text = (raw or "").strip()
    if not text:
        return None
    return _UOM_ALIASES.get(text.casefold())


def is_approved_uom(raw: str | None) -> bool:
    """True when the text is already an approved abbreviation, exactly."""
    text = (raw or "").strip()
    if not text:
        return False
    return text in set(_UOM_ALIASES.values())


def format_measurement(value: str | float | None, unit: str | None = None) -> str:
    """Write one measurement in house style.

    `(50.25, 'inches') → '50-1/4 in'`, `(120, 'V') → '120 V'`. An unrecognised
    unit is kept verbatim rather than dropped — losing it would be worse than
    printing a non-standard one, and the scorer flags it.
    """
    if value is None:
        return ""

    if isinstance(value, (int, float)):
        text = to_trade_fraction(value) or str(value)
    else:
        text = normalize_fraction_text(str(value).strip())

    if not text:
        return ""

    unit_text = (unit or "").strip()
    if not unit_text:
        return text

    approved = canonical_uom(unit_text) or unit_text
    if approved in _TIGHT_UNITS:
        return f"{text}{approved}"
    return f"{text} {approved}"


# `1/2"`, `18in`, `120V`, `41 dBA` — a number glued to or spaced from a unit.
_MEASUREMENT_RE = re.compile(
    r"(?P<num>\d+(?:\.\d+)?(?:[-\s]\d+/\d+)?|\d+/\d+)"
    r"\s*"
    r"(?P<unit>\"|”|'|’|[A-Za-z°]{1,5}\b)"
)

# The dimension separator in feed text is glued on: `14"x1/8"x1"`. House style
# spaces it, the way the delivery rows write `24 in W x 24-1/4 in D`.
_DIMENSION_JOIN_RE = re.compile(
    r"(?<=[\d\"'A-Za-z])\s*[x×]\s*(?=\d)",
    re.I,
)


def space_dimension_separators(text: str) -> str:
    """`14 inx1/8 in` → `14 in x 1/8 in`."""
    if not text:
        return text
    return _DIMENSION_JOIN_RE.sub(" x ", text)


def normalize_measurements(text: str) -> str:
    """Rewrite every measurement inside a free-text string to house style."""
    if not text:
        return text

    def _replace(match: re.Match[str]) -> str:
        unit = canonical_uom(match.group("unit"))
        if unit is None:
            # Not a unit — probably part of a word. Leave it alone.
            return match.group(0)
        return format_measurement(match.group("num"), unit)

    return space_dimension_separators(_MEASUREMENT_RE.sub(_replace, text))
