"""Build the five description rewrites.

The same product information is written five times at five lengths and casings
— for the till receipt, the mobile app, the search results page, the product
page and the marketing copy. The formulas below are read off the two
ground-truth delivery rows:

    MOBILE_DESC   Manufacturer Brand, Item Type, Series, MPN        (60–80 ch)
    INVOICE_DESC  ITEM TYPE + compressed key attributes    (≤40 ch, UPPERCASE)
    SHORT_DESC    Brand Series MPN Item Type With…, key attributes
    LONG_DESC1    Brand Item Type With…, every attribute in category order
    RETAIL_DESC   Series Item Type, key attributes            (no brand)

Every builder assembles from values that were *recovered*, never from model
knowledge, and every builder enforces its own character limit. A build that
cannot meet its limit is trimmed at a word boundary and reported, so the
character-limit compliance metric measures something real.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from shared.delivery_format import CHAR_LIMITS
from shared.enrichment.attributes import AttributeSlot, filled_slots
from shared.vocab.uom import format_measurement

# Attributes that carry a product's identity, in the order a title wants them.
_TITLE_ATTRIBUTE_ORDER: tuple[str, ...] = (
    "Mounting Type",
    "Number of Wash Cycles",
    "Grit",
    "Size",
    "Nominal Size",
    "Wattage",
    "Color Temperature",
    "Voltage Rating",
    "Amperage Rating",
    "Quantity per Package",
    "Material",
    "Color",
)

# How an attribute reads inside a title, when its bare value would be unclear.
_TITLE_PHRASES: dict[str, str] = {
    "Mounting Type": "{value} Mounting",
    "Number of Wash Cycles": "{value}-Wash Cycle",
    "Grit": "{value} Grit",
    "Quantity per Package": "{value} per Package",
}

# Compression used only by INVOICE_DESC, where 40 characters is the whole budget.
# `BUILT-IN` is `BLTLN` because that is what the feed and the ground-truth
# invoice line both write, and `tokens.ABBREVIATIONS` expands it back the same way.
_INVOICE_ABBREVIATIONS: dict[str, str] = {
    "BLACK STAINLESS STEEL": "BSST",
    "STAINLESS STEEL": "SST",
    "WHITE": "WH",
    "BLACK": "BK",
    "ALUMINUM": "ALUM",
    "COMPOSITE": "CMP",
    "BUILT-IN": "BLTLN",
    "REFRIGERATOR": "REFRIG",
    "MICROWAVE": "MCRWV",
    "STANDARD": "STD",
    "PACKAGE": "PKG",
    "EXTERIOR": "EXT",
    "INTERIOR": "INT",
    "HORIZONTAL": "HORIZ",
    "ADJUSTABLE": "ADJ",
}

# Longest phrase first, or `BLACK STAINLESS STEEL` loses its tail to the
# `STAINLESS STEEL` rule and compresses to `BK SST` instead of `BSST` — three
# characters wasted out of forty, on the column with the tightest budget.
_INVOICE_REPLACEMENTS: tuple[tuple[str, str], ...] = tuple(
    sorted(_INVOICE_ABBREVIATIONS.items(), key=lambda item: -len(item[0]))
)

# MOBILE_DESC drops the trademark symbols the other rewrites keep — the
# ground-truth rows read `Whirlpool, Dishwasher, …`, not `Whirlpool®, …`.
_SYMBOLS = ("®", "™", "©")


@dataclass
class DescriptionSet:
    """The five rewrites, plus the fields built alongside them."""

    mobile: str = ""
    invoice: str = ""
    short: str = ""
    long: str = ""
    retail: str = ""
    product_name: str = ""
    marketing: str = ""
    features: list[str] = field(default_factory=list)
    # Columns whose limit could not be met, and what went wrong.
    violations: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class DescriptionInput:
    """Everything the builders are allowed to draw on."""

    item_type: str
    brand: str | None = None
    manufacturer: str | None = None
    series: str | None = None
    mpn: str | None = None
    with_clause: str | None = None
    slots: tuple[AttributeSlot, ...] = ()


def build(source: DescriptionInput) -> DescriptionSet:
    """Build every description this row has enough material for."""
    out = DescriptionSet()
    if not source.item_type:
        # Without a product noun there is no sentence to build. Abstain rather
        # than emit "Whirlpool® , 120 V".
        return out

    out.product_name = source.item_type
    out.mobile = _build_mobile(source, out)
    out.invoice = _build_invoice(source, out)
    out.short = _build_short(source, out)
    out.long = _build_long(source, out)
    out.retail = _build_retail(source)
    return out


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------


def _build_mobile(source: DescriptionInput, out: DescriptionSet) -> str:
    """`Whirlpool, Dishwasher, Eco Series, WDTS7024RZ, Built-in Mounting`.

    The 60–80 window is narrow enough that the identity prefix has to flex, and
    the two ground-truth rows show it flexing in both directions. The Frigidaire
    row leads with `Rheem Manufacturing FRIGIDAIRE`; the Whirlpool row leads with
    `Whirlpool` alone even though `Whirlpool Corporation Whirlpool` would have
    fitted. What separates them is the stutter: the brand is already inside the
    manufacturer's name on the Whirlpool row and is not on the Frigidaire one.
    So the manufacturer is dropped when it repeats the brand, or when keeping it
    would breach the ceiling — the tail is never cut off mid-attribute.
    """
    minimum, maximum = CHAR_LIMITS["MOBILE_DESC"]
    manufacturer, brand = _plain(source.manufacturer), _plain(source.brand)
    both = " ".join(part for part in (manufacturer, brand) if part)

    stutters = bool(brand and manufacturer and brand.casefold() in manufacturer.casefold())

    # Preference order, best first. The stuttering lead is kept as a fallback
    # rather than deleted: a repeated word reads badly, but a line under the
    # floor breaks the spec, and only one of those is a defect.
    leads = [brand or manufacturer] if stutters else [both]
    leads += [both, brand or manufacturer, ""]

    def _assemble(lead: str) -> str:
        parts = [lead, source.item_type, source.series, source.mpn]
        return ", ".join(part for part in parts if part)

    fallback = ""
    for lead in dict.fromkeys(leads):  # de-duplicate, order preserved
        text = _assemble(lead)
        if maximum and len(text) > maximum:
            continue
        text = _pad_to_floor(text, source.slots, minimum, maximum)
        if not minimum or len(text) >= minimum:
            return _enforce(text, "MOBILE_DESC", out)
        fallback = fallback or text

    return _enforce(fallback or _assemble(""), "MOBILE_DESC", out)


def _pad_to_floor(
    text: str,
    slots: tuple[AttributeSlot, ...],
    minimum: int | None,
    maximum: int | None,
) -> str:
    """Append recovered attributes until the floor is met, the way truth does.

    The ground-truth Whirlpool row reaches 63 characters by appending
    `Built-in Mounting`. Every filled slot is fair game, not just the handful a
    title would carry — but nothing is ever invented to close the gap, so a
    line with no attributes left stays short and gets reported.
    """
    if not minimum or len(text) >= minimum:
        return text
    for phrase in _all_phrases(slots):
        if len(text) >= minimum:
            break
        if phrase in text:
            continue
        candidate = f"{text}, {phrase}"
        if maximum and len(candidate) > maximum:
            continue
        text = candidate
    return text


def _build_invoice(source: DescriptionInput, out: DescriptionSet) -> str:
    """`DISHWASHER LEG 5 SST 120V 15A 50-1/4IN` — 40 characters, uppercase."""
    _, maximum = CHAR_LIMITS["INVOICE_DESC"]
    budget = maximum or 40

    text = _compress(source.item_type.upper())
    if len(text) > budget:
        # The product noun alone overruns: nothing to drop, so trim and say so.
        out.violations["INVOICE_DESC"] = f"trimmed to the {budget}-character limit"
        return _trim(text, budget)

    for slot in _ordered_slots(source.slots):
        token = _invoice_token(slot)
        if not token:
            continue
        candidate = f"{text} {token}"
        if len(candidate) > budget:
            continue
        text = candidate

    return text.strip()


def _build_short(source: DescriptionInput, out: DescriptionSet) -> str:
    """`FRIGIDAIRE® Professional Series PDSH4816AF Dishwasher With CleanBoost™, …`."""
    head = " ".join(
        part
        for part in (source.brand, source.series, source.mpn, source.item_type)
        if part
    )
    if source.with_clause:
        head = f"{head} {source.with_clause}"

    phrases = _title_phrases(source.slots)
    text = ", ".join([head, *phrases]) if phrases else head
    return _enforce(text, "SHORT_DESC", out)


def _build_long(source: DescriptionInput, out: DescriptionSet) -> str:
    """Brand, item type, then every filled attribute in the category's order."""
    head = " ".join(part for part in (source.brand, source.item_type) if part)
    if source.with_clause:
        head = f"{head} {source.with_clause}"

    parts: list[str] = [head]
    if source.series:
        parts.append(source.series)

    extra: list[str] = []
    for slot in filled_slots(list(source.slots)):
        if slot.label == "Additional Information":
            # Printed last, with its own lead-in, as the ground-truth rows do.
            extra.append(f"Additional Information: {_slot_text(slot)}")
            continue
        parts.append(_long_phrase(slot))

    text = ", ".join(part for part in parts if part)
    if extra:
        text = ", ".join([text, *extra])
    return _enforce(text, "LONG_DESC1", out)


def _build_retail(source: DescriptionInput) -> str:
    """`Professional Series Dishwasher, Leg Mounting, 5-Wash Cycle, …` — no brand."""
    head = " ".join(part for part in (source.series, source.item_type) if part)
    phrases = _title_phrases(source.slots)
    return ", ".join([head, *phrases]) if phrases else head


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ordered_slots(slots: tuple[AttributeSlot, ...]) -> list[AttributeSlot]:
    """Filled slots, ranked by how much they identify the product."""
    filled = filled_slots(list(slots))
    rank = {label: i for i, label in enumerate(_TITLE_ATTRIBUTE_ORDER)}
    return sorted(filled, key=lambda slot: rank.get(slot.label, len(rank)))


def _slot_text(slot: AttributeSlot) -> str:
    return format_measurement(slot.value, slot.uom) if slot.uom else slot.value


def _title_phrases(slots: tuple[AttributeSlot, ...], limit: int = 4) -> list[str]:
    """The handful of attributes a title or retail description carries."""
    phrases: list[str] = []
    for slot in _ordered_slots(slots):
        if slot.label not in _TITLE_ATTRIBUTE_ORDER:
            continue
        template = _TITLE_PHRASES.get(slot.label, "{value}")
        phrases.append(template.format(value=_slot_text(slot)))
        if len(phrases) >= limit:
            break
    return phrases


def _all_phrases(slots: tuple[AttributeSlot, ...]) -> list[str]:
    """Every filled attribute as a phrase, title-worthy ones first.

    MOBILE_DESC uses this rather than `_title_phrases`: it has a floor to meet,
    and a real recovered attribute — even one a title would skip — beats
    reporting the row as short.
    """
    phrases: list[str] = []
    for slot in _ordered_slots(slots):
        if slot.label == "Additional Information":
            continue
        template = _TITLE_PHRASES.get(slot.label, "{value}")
        phrases.append(template.format(value=_slot_text(slot)))
    return phrases


def _long_phrase(slot: AttributeSlot) -> str:
    """Long descriptions name the measurement, not the label, where it reads."""
    text = _slot_text(slot)
    template = _TITLE_PHRASES.get(slot.label)
    if template:
        return template.format(value=text)
    if slot.label in {"Sound Level"}:
        return f"{text} Sound Level"
    if slot.label in {"Depth With Door Open", "Minimum Height", "Maximum Height"}:
        return f"{text} {slot.label}"
    return text


def _invoice_token(slot: AttributeSlot) -> str:
    """One compressed attribute for the receipt line: `120V`, `50-1/4IN`, `SST`."""
    value = (slot.value or "").strip()
    if not value:
        return ""
    # Units glue on at this width — `120V`, not `120 V`.
    token = f"{value}{slot.uom}" if slot.uom else value
    return _compress(token.upper())


def _compress(text: str) -> str:
    out = text
    for full, short in _INVOICE_REPLACEMENTS:
        out = out.replace(full, short)
    return " ".join(out.split())


def _plain(text: str | None) -> str:
    """Drop trademark symbols — `FRIGIDAIRE®` → `FRIGIDAIRE`."""
    out = text or ""
    for symbol in _SYMBOLS:
        out = out.replace(symbol, "")
    return " ".join(out.split())


def _enforce(text: str, column: str, out: DescriptionSet) -> str:
    """Apply the column's character limit, trimming on a word boundary."""
    minimum, maximum = CHAR_LIMITS.get(column, (None, None))
    result = " ".join(text.split())

    if maximum and len(result) > maximum:
        result = _trim(result, maximum)
        out.violations[column] = f"trimmed to the {maximum}-character limit"

    if minimum and len(result) < minimum:
        # Reported, not padded with filler — inventing words to hit a floor is
        # exactly the failure mode this system exists to avoid.
        out.violations[column] = f"below the {minimum}-character minimum"

    return result


def _trim(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    # Prefer the last clause boundary, then the last word boundary.
    for separator in (", ", " "):
        index = cut.rfind(separator)
        if index > limit // 2:
            return cut[:index].rstrip(" ,")
    return cut.rstrip(" ,")
