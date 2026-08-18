"""Resolve a catalog row's manufacturer and brand to approved values.

The feed makes this harder than it looks:

* `Unilog_Brand` is `-- No Unilog Brand --` on all 1,000 rows and `E1_Brand` is
  a placeholder on 799 of them. Placeholders are not data.
* `Part_Manuf` frequently names a **distributor**, not a manufacturer — `Boise
  Cascade`, `Parksite`, `Appliance Dealers Cooperative`. The real maker is
  usually named inside `Part_Desc` instead (`Speed Queen`, `Trex`, `HardiePanel`).

So the resolution order is: an agreed brand column, then a brand named in the
description, then the manufacturer's own paired brand — and when the row's
`Part_Manuf` is a distributor, the description hint is allowed to *override* it,
because a wholesaler in MANUFACTURER_NAME is simply wrong.

Rule findings from `brand_evaluator.evaluate_part` are kept as-is; this module
adds canonicalisation on top rather than replacing that logic.
"""

from __future__ import annotations

from dataclasses import dataclass

from shared.brand_evaluator import PartEvaluation, evaluate_part
from shared.catalog_parser import CatalogPart
from shared.vocab.manufacturers import (
    Manufacturer,
    appliance_brand_from_mpn,
    brand_from_description,
    canonical_brand,
    known_domain,
    manufacturer_for_brand,
    resolve_manufacturer,
)


@dataclass(frozen=True)
class BrandResolution:
    """Who made this, under what brand, and how sure we are."""

    manufacturer_name: str | None = None
    brand_name: str | None = None
    domain: str | None = None
    manufacturer_source: str = ""
    brand_source: str = ""
    confidence: float = 0.0
    evaluation: PartEvaluation | None = None
    # Set when Part_Manuf named a distributor and the description corrected it.
    corrected_distributor: str | None = None

    @property
    def resolved(self) -> bool:
        return bool(self.manufacturer_name or self.brand_name)


def resolve(part: CatalogPart, *, is_appliance: bool = False) -> BrandResolution:
    """Best manufacturer/brand pair for one catalog row.

    `is_appliance` unlocks model-number prefix matching, which is reliable
    within appliances and ambiguous outside them.
    """
    evaluation = evaluate_part(part)

    feed_manufacturer = resolve_manufacturer(part.part_manuf)
    desc_brand = brand_from_description(part.part_desc)
    hint_source = "description"
    if desc_brand is None and is_appliance:
        desc_brand = appliance_brand_from_mpn(part.mfg_part_num)
        hint_source = "mpn-prefix"
    column_brand = _agreed_column_brand(part)

    # A brand column that agrees across channels is the strongest signal there
    # is — a human already curated it.
    if column_brand:
        brand = canonical_brand(column_brand)
        maker = manufacturer_for_brand(brand) or feed_manufacturer
        return BrandResolution(
            manufacturer_name=_manufacturer_name(maker, feed_manufacturer),
            brand_name=brand,
            domain=known_domain(maker),
            manufacturer_source="brand-column" if maker else "",
            brand_source="brand-column",
            confidence=0.9,
            evaluation=evaluation,
        )

    # Distributor in Part_Manuf: the description knows better.
    if feed_manufacturer is not None and feed_manufacturer.is_distributor:
        if desc_brand:
            maker = manufacturer_for_brand(desc_brand)
            return BrandResolution(
                manufacturer_name=maker.name if maker else None,
                brand_name=desc_brand,
                domain=known_domain(maker),
                manufacturer_source=hint_source if maker else "",
                brand_source=hint_source,
                confidence=0.7,
                evaluation=evaluation,
                corrected_distributor=feed_manufacturer.name,
            )
        # No hint — a distributor name is still not a manufacturer, so abstain.
        return BrandResolution(
            manufacturer_source="",
            brand_source="",
            confidence=0.0,
            evaluation=evaluation,
            corrected_distributor=feed_manufacturer.name,
        )

    if feed_manufacturer is not None:
        # Description hint wins on brand when the manufacturer makes several.
        brand = desc_brand or feed_manufacturer.brand
        return BrandResolution(
            manufacturer_name=feed_manufacturer.name,
            brand_name=brand,
            domain=known_domain(feed_manufacturer),
            manufacturer_source="part-manuf",
            brand_source=hint_source if desc_brand else "part-manuf",
            confidence=0.85,
            evaluation=evaluation,
        )

    # Unknown manufacturer string — fall back to whatever the description names.
    if desc_brand:
        maker = manufacturer_for_brand(desc_brand)
        return BrandResolution(
            manufacturer_name=maker.name if maker else None,
            brand_name=desc_brand,
            domain=known_domain(maker),
            manufacturer_source=hint_source if maker else "",
            brand_source=hint_source,
            confidence=0.6,
            evaluation=evaluation,
        )

    return BrandResolution(evaluation=evaluation)


def _agreed_column_brand(part: CatalogPart) -> str | None:
    """A brand present in the columns, once placeholders are discarded."""
    values = [
        value
        for value in (part.e1_brand_norm, part.unilog_brand_norm, part.dib_brand_norm)
        if value
    ]
    if not values:
        return None
    keys = {_key(value) for value in values}
    if len(keys) > 1:
        # Columns disagree — that is a review item, not something to average.
        return None
    return values[0]


def _key(value: str) -> str:
    return "".join(ch for ch in value.casefold() if ch.isalnum())


def _manufacturer_name(
    maker: Manufacturer | None, feed: Manufacturer | None
) -> str | None:
    if maker is not None and not maker.is_distributor:
        return maker.name
    if feed is not None and not feed.is_distributor:
        return feed.name
    return None
