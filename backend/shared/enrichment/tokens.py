"""Pull structured facts out of an abbreviated part description.

`Part_Desc` is the only real content in the feed. It is short, abbreviated and
inconsistent — `49-94-1940 Milw 14"x1/8"x1" Masonry Cut Off Disc`,
`564922 60W Led BA11 50k 3pk`, `1x6-12' Brownstone Grooved - Harvest Azek PVC
Decking` — and everything downstream (attributes, all five descriptions) is
built from what this module can recover from it.

Deliberately regex-driven and anchored, in the same spirit as the `FieldSpec`
table in `evidence_service/extraction.py`: a pattern fires on a recognisable
shape, or the fact is simply not produced. A bare number with no context stays
unclaimed rather than being guessed into a field.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from shared.vocab.uom import canonical_uom, format_measurement

# Confidence bands. A shape that can only mean one thing scores high; one that
# leans on convention (`Wh` = White) scores lower and stays reviewable.
CERTAIN = 0.95
LIKELY = 0.8
CONVENTIONAL = 0.6


@dataclass(frozen=True)
class Fact:
    """One recovered attribute, with the text it came from."""

    label: str
    value: str
    uom: str | None = None
    confidence: float = LIKELY
    quote: str = ""

    def display(self) -> str:
        return format_measurement(self.value, self.uom) if self.uom else self.value


@dataclass
class TokenScan:
    """Everything recovered from one description."""

    facts: list[Fact] = field(default_factory=list)
    # Description with the part number and recognised tokens stripped — what's
    # left is the product noun phrase the title builders want.
    residual: str = ""
    part_number: str | None = None

    def by_label(self, label: str) -> Fact | None:
        for fact in self.facts:
            if fact.label == label:
                return fact
        return None

    def labels(self) -> set[str]:
        return {fact.label for fact in self.facts}


# ---------------------------------------------------------------------------
# Abbreviation expansion
# ---------------------------------------------------------------------------

# Trade shorthand → the word the delivery format spells out. Applied on word
# boundaries only, so `SS` in `PDSH4816AF` is untouched.
ABBREVIATIONS: dict[str, str] = {
    "lt": "Light",
    "lts": "Lights",
    "elect": "Electric",
    "el": "Electric",
    "wh": "White",
    "bk": "Black",
    "blk": "Black",
    "bl": "Blue",
    "gr": "Green",
    "ss": "Stainless Steel",
    "sst": "Stainless Steel",
    "bss": "Black Stainless Steel",
    "brs": "Brass",
    "alum": "Aluminum",
    "galv": "Galvanized",
    "ext": "Exterior",
    "int": "Interior",
    # `sq` is deliberately absent: it is `Square` on decking rows (`Sq Edge`)
    # and `Speed Queen` on appliance rows (`TV2000WN SQ Elect Washer`).
    # Expanding it would be wrong half the time, so it stays as written.
    "rd": "Round",
    "rnd": "Round",
    "horiz": "Horizontal",
    "vert": "Vertical",
    "bal": "Baluster",
    "bals": "Balusters",
    "bltln": "Built-In",
    "bltin": "Built-In",
    "fridge": "Refrigerator",
    "refrig": "Refrigerator",
    "dshwshr": "Dishwasher",
    "mcrwv": "Microwave",
    "pkg": "Package",
    "asst": "Assorted",
    "hd": "Heavy Duty",
    "med": "Medium",
    "lrg": "Large",
    "sm": "Small",
    "adj": "Adjustable",
    "cmpst": "Composite",
    "clr": "Clear",
    "bttl": "Bottle",
    "rachet": "Ratchet",
    "milw": "Milwaukee",
    "sq ft": "Square Foot",
    "lin ft": "Linear Foot",
}

_ABBREV_RE = re.compile(
    r"\b(" + "|".join(sorted(map(re.escape, ABBREVIATIONS), key=len, reverse=True)) + r")\b",
    re.I,
)


def expand_abbreviations(text: str) -> str:
    """`'42275BK Kichler Ceiling Lt'` → `'42275BK Kichler Ceiling Light'`."""
    if not text:
        return text

    def _replace(match: re.Match[str]) -> str:
        return ABBREVIATIONS.get(match.group(1).casefold(), match.group(0))

    return _ABBREV_RE.sub(_replace, text)


# ---------------------------------------------------------------------------
# Fact patterns
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TokenSpec:
    """One recognisable shape in a description."""

    label: str
    pattern: re.Pattern[str]
    uom: str | None = None
    confidence: float = LIKELY
    # Rewrites the captured text; None keeps the raw capture.
    transform: str | None = None


def _spec(
    label: str,
    pattern: str,
    uom: str | None = None,
    confidence: float = LIKELY,
    transform: str | None = None,
) -> TokenSpec:
    return TokenSpec(
        label=label,
        pattern=re.compile(pattern, re.I),
        uom=uom,
        confidence=confidence,
        transform=transform,
    )


# One number in any form the feed writes it: `1-1/2`, `1/2`, `2.75`, `18`.
# Mixed fraction first, then bare fraction, so `1/2` is never read as `1`.
_NUMBER = r"(?:\d+[-\s]\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"

# Order matters: earlier specs claim their text first, so a more specific shape
# must come before the general one it would otherwise be swallowed by.
TOKEN_SPECS: tuple[TokenSpec, ...] = (
    # -- nominal lumber/decking: 1x6-12', 7/8nx6-20' ----------------------
    # Ahead of the generic dimensions, which would otherwise take `1x6`.
    _spec(
        "Nominal Size",
        rf"(?P<val>{_NUMBER}n?\s*[x×]\s*\d+\s*-\s*\d+')",
        confidence=CERTAIN,
    ),
    # -- three-part dimension: 14"x1/8"x1" --------------------------------
    _spec(
        "Size",
        rf"(?P<val>{_NUMBER}\s*\"?\s*[x×]\s*{_NUMBER}\s*\"?\s*[x×]\s*{_NUMBER}\s*\"?)",
        confidence=CERTAIN,
    ),
    # -- two-part dimension: 1/2"x18", 4'x10', 2.75x30 --------------------
    _spec(
        "Size",
        rf"(?P<val>{_NUMBER}\s*[\"']?\s*[x×]\s*{_NUMBER}\s*[\"']?)",
        confidence=CERTAIN,
    ),
    # -- electrical --------------------------------------------------------
    _spec("Voltage Rating", r"(?P<val>\d+(?:V/\d+)?)\s*V(?:AC|DC)?\b", uom="V", confidence=CERTAIN),
    _spec("Amperage Rating", r"(?P<val>\d+(?:\.\d+)?)\s*(?:A|Amp|Amps)\b", uom="A", confidence=CERTAIN),
    _spec("Wattage", r"(?P<val>\d+(?:\.\d+)?)\s*W\b", uom="W", confidence=CERTAIN),
    _spec("Horsepower", r"(?P<val>\d+(?:\.\d+)?)\s*HP\b", uom="HP", confidence=CERTAIN),
    _spec("Phase", r"(?P<val>\d)\s*PH\b", uom="PH", confidence=CERTAIN),
    _spec("Battery Capacity", r"(?P<val>\d+(?:\.\d+)?)\s*Ah\b", uom="Ah", confidence=CERTAIN),
    # -- lighting ----------------------------------------------------------
    _spec("Color Temperature", r"\b(?P<val>\d{2})K\b", uom="K", confidence=LIKELY, transform="kelvin_short"),
    _spec("Lumens", r"(?P<val>\d+)\s*(?:lm|lumens?)\b", uom="lm", confidence=CERTAIN),
    _spec("Bulb Shape", r"\b(?P<val>(?:PAR|BR|BA|BT|MR|T|A)\d{1,2})\b", confidence=LIKELY),
    _spec("Base Type", r"\b(?P<val>E26|E12|E39|GU10|GU24|G9|Med(?:ium)?)\b", confidence=CONVENTIONAL),
    # -- abrasives ---------------------------------------------------------
    _spec("Grit", r"\bP(?P<val>\d{2,4})\b", confidence=CERTAIN),
    _spec("Grit", r"\b(?P<val>\d{2,4})\s*Grit\b", confidence=CERTAIN),
    # -- packaging ---------------------------------------------------------
    _spec("Quantity per Package", r"\b(?P<val>\d+)\s*pk\b", uom="PK", confidence=CERTAIN),
    _spec("Quantity per Package", r"\b(?P<val>\d+)\s*pc\b", uom="pc", confidence=CERTAIN),
    _spec("Quantity per Package", r"\b(?P<val>\d+)\s*(?:Disc|Sheet|Belt|Roll)s?/Box\b", uom="BX", confidence=CERTAIN),
    # -- sound -------------------------------------------------------------
    _spec("Sound Level", r"(?P<val>\d+)\s*dBA?\b", uom="dBA", confidence=CERTAIN),
    # -- wire --------------------------------------------------------------
    _spec("Conductor Size", r"\b(?P<val>\d{1,2}(?:/\d)?)-(?:\d)\b(?=\s+(?:SO|SJ|UF|THHN|NM))", confidence=LIKELY),
    # -- single dimension with a unit: 6", 15", 12' ------------------------
    _spec("Length", rf"(?P<val>{_NUMBER})\s*'", uom="ft", confidence=LIKELY),
    _spec("Diameter", rf"(?P<val>{_NUMBER})\s*\"", uom="in", confidence=CONVENTIONAL),
)

# Colour and material words, matched whole so `SS` inside a model number is safe.
_COLOR_WORDS: dict[str, str] = {
    "wh": "White",
    "white": "White",
    "bk": "Black",
    "blk": "Black",
    "black": "Black",
    "ss": "Stainless Steel",
    "sst": "Stainless Steel",
    "bss": "Black Stainless Steel",
    "bisque": "Bisque",
    "almond": "Almond",
    "chrome": "Chrome",
    "nickel": "Brushed Nickel",
    "bronze": "Bronze",
    "clr": "Clear",
}

_MATERIAL_WORDS: dict[str, str] = {
    "sst": "Stainless Steel",
    "ss": "Stainless Steel",
    "brs": "Brass",
    "brass": "Brass",
    "alum": "Aluminum",
    "aluminum": "Aluminum",
    "pvc": "PVC",
    "composite": "Composite",
    "cmpst": "Composite",
    "steel": "Steel",
    "wood": "Wood",
    "vinyl": "Vinyl",
    "fiberglass": "Fiberglass",
    "masonry": "Masonry",
}

_COLOR_RE = re.compile(
    r"\b(" + "|".join(sorted(_COLOR_WORDS, key=len, reverse=True)) + r")\b", re.I
)
_MATERIAL_RE = re.compile(
    r"\b(" + "|".join(sorted(_MATERIAL_WORDS, key=len, reverse=True)) + r")\b", re.I
)

# A leading alphanumeric code is the manufacturer part number, e.g.
# `DCB518ASTS06G ...`, `49-94-1940 Milw ...`, `564922 60W Led ...`.
_LEADING_PART_RE = re.compile(r"^\s*(?P<pn>[A-Z0-9][A-Z0-9\-./]{3,}[A-Z0-9])\b", re.I)

# Everything after ` - ` is usually the qualifier clause, e.g.
# `... - Display Only`, `... - Cubitron II 50 Disc/Box`.
_QUALIFIER_RE = re.compile(r"\s+-\s+(?P<text>.+)$")


def _kelvin_short(value: str) -> str:
    """`50k` on a lamp means 5000 K, not 50 K."""
    try:
        return str(int(value) * 100)
    except ValueError:
        return value


_TRANSFORMS = {"kelvin_short": _kelvin_short}


# `1x6-12'`, `4'x10'`, `2.75x30` open a row but are dimensions, not codes.
# Catching these matters: a dimension in MANUFACTURER_PART_NUMBER is worse than
# an empty one, because it looks plausible.
_DIMENSION_HEAD_RE = re.compile(r"^\d+(?:/\d+)?n?[x×]\d", re.I)


def leading_part_number(description: str) -> str | None:
    """The part code at the head of a description, if there is one.

    Both `DCB518ASTS06G` and `49-94-1940` are real part numbers, so a code need
    not contain letters — it only has to not be a dimension.
    """
    match = _LEADING_PART_RE.match(description or "")
    if match is None:
        return None
    candidate = match.group("pn")
    if not re.search(r"\d", candidate):
        return None
    if _DIMENSION_HEAD_RE.match(candidate):
        return None
    return candidate


def qualifier_clause(description: str) -> str | None:
    """The ` - …` tail, which usually carries series or condition notes."""
    match = _QUALIFIER_RE.search(description or "")
    return match.group("text").strip() if match else None


def scan(description: str) -> TokenScan:
    """Recover every fact this module can see in one part description."""
    result = TokenScan(residual=description or "")
    if not description:
        return result

    result.part_number = leading_part_number(description)

    # Work on a copy where claimed spans are blanked out, so two specs cannot
    # both harvest the same characters.
    remaining = description
    if result.part_number:
        remaining = remaining.replace(result.part_number, " ", 1)

    seen_labels: set[str] = set()
    for spec in TOKEN_SPECS:
        match = spec.pattern.search(remaining)
        if match is None:
            continue
        # One value per label — the first, most specific spec wins.
        if spec.label in seen_labels:
            continue
        raw = match.group("val").strip()
        if not raw:
            continue
        value = _TRANSFORMS[spec.transform](raw) if spec.transform else raw
        result.facts.append(
            Fact(
                label=spec.label,
                value=_tidy_value(value),
                uom=canonical_uom(spec.uom) if spec.uom else None,
                confidence=spec.confidence,
                quote=match.group(0).strip(),
            )
        )
        seen_labels.add(spec.label)
        remaining = remaining[: match.start()] + " " + remaining[match.end() :]

    _add_word_fact(result, remaining, "Color", _COLOR_RE, _COLOR_WORDS, seen_labels)
    _add_word_fact(result, remaining, "Material", _MATERIAL_RE, _MATERIAL_WORDS, seen_labels)

    result.residual = _clean_residual(remaining)
    return result


def _add_word_fact(
    result: TokenScan,
    text: str,
    label: str,
    pattern: re.Pattern[str],
    lookup: dict[str, str],
    seen: set[str],
) -> None:
    if label in seen:
        return
    match = pattern.search(text)
    if match is None:
        return
    value = lookup.get(match.group(1).casefold())
    if not value:
        return
    result.facts.append(
        Fact(
            label=label,
            value=value,
            confidence=CONVENTIONAL,
            quote=match.group(0),
        )
    )
    seen.add(label)


def _tidy_value(value: str) -> str:
    """Collapse whitespace and normalise the dimension separator."""
    text = re.sub(r"\s+", " ", value).strip()
    text = re.sub(r"\s*[x×]\s*", " x ", text, flags=re.I)
    return text.strip(" -")


def _clean_residual(text: str) -> str:
    """What's left once the recognised tokens are lifted out."""
    cleaned = re.sub(r"\s+", " ", text)
    cleaned = re.sub(r"\s*-\s*$", "", cleaned)
    return cleaned.strip(" -,")
