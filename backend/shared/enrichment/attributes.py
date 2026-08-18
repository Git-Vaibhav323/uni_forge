"""Order recovered facts into the `ATTRIBUTE_LABEL/VALUE/UOM n` triples.

Attribute order belongs to the category, not the product. The ground-truth
dishwasher rows print `Model` with an empty value rather than closing the gap,
so a buyer comparing two dishwashers reads the same attribute in the same slot
on both. This module reproduces that: it walks the category's
`attribute_order`, filling each slot from the facts when one matches and
leaving the label in place when none does.

Facts the category does not list are appended afterwards rather than dropped —
a recovered value with nowhere to sit is still worth delivering.
"""

from __future__ import annotations

from dataclasses import dataclass

from shared.delivery_format import MAX_ATTRIBUTES
from shared.enrichment.tokens import Fact
from shared.vocab.taxonomy import Category

# Facts whose label differs from the category's wording. Deliberately tight: a
# `1/2" x 18"` belt size is not a diameter, and `1x6-16'` is not a thickness.
# Filing a value under a label that means something else is worse than leaving
# the slot empty, because the wrong reading is invisible downstream.
_LABEL_SYNONYMS: dict[str, tuple[str, ...]] = {
    "Size": ("Size", "Nominal Size"),
    "Nominal Size": ("Nominal Size", "Size"),
    "Overall Length": ("Overall Length", "Length"),
    "Number of Wash Cycles": ("Number of Wash Cycles", "Wash Cycles"),
    "Speed": ("Speed", "RPM"),
}


@dataclass(frozen=True)
class AttributeSlot:
    """One printed triple."""

    label: str
    value: str
    uom: str | None
    confidence: float
    # False when the category demanded the label but no fact filled it.
    filled: bool


def build_slots(facts: list[Fact], category: Category | None) -> list[AttributeSlot]:
    """Lay facts out in the category's fixed order, gaps kept in place."""
    by_label: dict[str, Fact] = {}
    for fact in facts:
        by_label.setdefault(fact.label, fact)

    slots: list[AttributeSlot] = []
    used: set[str] = set()

    for label in (category.attribute_order if category else ()):
        fact = _match(label, by_label, used)
        if fact is None:
            slots.append(
                AttributeSlot(label=label, value="", uom=None, confidence=0.0, filled=False)
            )
            continue
        used.add(fact.label)
        slots.append(
            AttributeSlot(
                label=label,
                value=fact.value,
                uom=fact.uom,
                confidence=fact.confidence,
                filled=True,
            )
        )

    # Anything recovered but not named by the category still gets delivered.
    for fact in facts:
        if fact.label in used:
            continue
        used.add(fact.label)
        slots.append(
            AttributeSlot(
                label=fact.label,
                value=fact.value,
                uom=fact.uom,
                confidence=fact.confidence,
                filled=True,
            )
        )

    slots = _trim_trailing_gaps(slots)
    return slots[:MAX_ATTRIBUTES]


def _match(label: str, by_label: dict[str, Fact], used: set[str]) -> Fact | None:
    for candidate in _LABEL_SYNONYMS.get(label, (label,)):
        fact = by_label.get(candidate)
        if fact is not None and fact.label not in used:
            return fact
    return None


def _trim_trailing_gaps(slots: list[AttributeSlot]) -> list[AttributeSlot]:
    """Drop empty labels hanging off the end.

    A gap between two filled attributes preserves the category's shape and is
    kept. A run of empty labels after the last value just pads the row.
    """
    end = len(slots)
    while end > 0 and not slots[end - 1].filled:
        end -= 1
    return slots[:end]


def filled_slots(slots: list[AttributeSlot]) -> list[AttributeSlot]:
    return [slot for slot in slots if slot.filled]
