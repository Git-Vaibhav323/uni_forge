"""Catalog enrichment — a 6-column feed row becomes a 252-column delivery row.

Stage order, each stage a module here:

    tokens      abbreviated description  → structured facts
    classify    description              → Dept / Class / Fine / Classpath
    brands      brand columns + hints    → canonical manufacturer and brand
    attributes  facts + category order   → ATTRIBUTE_LABEL/VALUE/UOM triples
    descriptions facts + identity        → the five rewrites and features
    assets      brand + part number      → the digital asset filenames
    sources     manufacturer identity    → MFR URL / Ref URL n
    pipeline    all of the above         → DeliveryRow

Every stage is a pure function over its inputs — no database, and no network
outside `sources`. Each value it produces carries where it came from, so the
`abstain, don't invent` rule can be checked per cell rather than per row.
"""

from __future__ import annotations

from shared.enrichment.pipeline import EnrichedPart, enrich_part, enrich_parts

__all__ = ["EnrichedPart", "enrich_part", "enrich_parts"]
