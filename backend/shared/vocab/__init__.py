"""Controlled vocabularies for catalog enrichment.

The Unilog brief ships six reference workbooks (LOV, UOM standards,
manufacturer/brand list, decimal-fraction table, category specs). They are not
in this repo — only `docs/architecture/unihack_solution.txt`, which describes
them. So each module here carries a compact table derived from the 1,000-row
input file and the ground-truth delivery rows, and `loader.py` prefers a real
workbook dropped into `seed_data/reference/` when one exists.

Nothing here reaches the network or the database.
"""

from __future__ import annotations

from shared.vocab.fractions import to_trade_fraction
from shared.vocab.manufacturers import resolve_manufacturer
from shared.vocab.taxonomy import classify_keywords
from shared.vocab.uom import canonical_uom, format_measurement

__all__ = [
    "canonical_uom",
    "classify_keywords",
    "format_measurement",
    "resolve_manufacturer",
    "to_trade_fraction",
]
