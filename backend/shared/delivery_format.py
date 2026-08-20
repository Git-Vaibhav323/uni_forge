"""The Unilog delivery format — the 252-column shape a finished catalog row
must take.

This module is the single source of truth for the output schema. The column
list mirrors ``seed_data/Unihack_ Expected Output - Delivery Format.csv``
exactly, order included; ``tests/unit/test_delivery_format.py`` asserts that
byte-for-byte, so drift is caught rather than shipped.

Two rules from context.md carry straight into this file:

* **Abstain, don't invent.** Every column starts empty. A value appears only
  when a caller sets it with a source. Anything a caller deliberately could not
  fill is recorded in ``withheld`` with a reason, so "blank" and "blank because
  we have no master data for UNSPSC" stay tellable apart.
* **Evidence-first.** Each set value carries its source and confidence, so the
  QA gate can be applied per cell instead of per row.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from io import StringIO

MAX_FEATURES = 20
MAX_ATTRIBUTES = 50

# Identity, classification and the five description rewrites.
_HEAD_COLUMNS: tuple[str, ...] = (
    "MFR URL",
    "Ref URL 1",
    "Ref URL 2",
    "Ref URL 3",
    "Ref URL 4",
    "Ref URL 5",
    "PART_NUMBER",
    "Dept",
    "Class",
    "Fine",
    "SKU - MY_PART_NUMBER",
    "Mfg_Part_Num",
    "Part_Desc",
    "E1_Brand",
    "Unilog_Brand",
    "DIB_Brand",
    "Part_Manuf",
    "MANUFACTURER_NAME",
    "BRAND_NAME",
    "TRADE_NAME",
    "MANUFACTURER_PART_NUMBER",
    "ALTERNATE_PART_NUMBER",
    "Classpath",
    "MOBILE_DESC",
    "INVOICE_DESC",
    "SHORT_DESC",
    "LONG_DESC1",
    "RETAIL_DESC",
    "MARKETING_DESCRIPTION",
)

# Sits between the feature block and the attribute triples.
_MID_COLUMNS: tuple[str, ...] = (
    "With",
    "Standard/Approvals",
    "Prop 65",
    "Application",
    "Includes",
    "Product Name",
)

# Identifiers, packaging, dimensions, digital assets, flags.
_TAIL_COLUMNS: tuple[str, ...] = (
    "UPC",
    "EAN",
    "GTIN",
    "UNSPSC",
    "Warranty",
    "List Price",
    "Selling Qty",
    "Selling UOM",
    "Standard Packaging Information",
    "LENGTH",
    "LENGTH_UOM",
    "HEIGHT",
    "HEIGHT_UOM",
    "WIDTH",
    "WIDTH_UOM",
    "WEIGHT",
    "WEIGHT_UOM",
    "VOLUME",
    "VOLUME_UOM",
    "Product Image",
    "Alternate Image 1",
    "Alternate Image 2",
    "Alternate Image 3",
    "Alternate Image 4",
    "SDS",
    "SDS_1",
    "Warranty Information",
    "Catalog",
    "Specification Sheet",
    "Instruction/Installation Manual",
    "Service Manual",
    "Owners/User Manual",
    "Line Drawing",
    "MTR",
    "RoHS",
    "Full Engineering Drawing",
    "Energy Star Guide",
    "Technical Bulletin",
    "Submittal",
    "Compatibility Chart",
    "Size Chart",
    "Product Label/Insert",
    "Video Link",
    "Video Link 1",
    "Country Of Origin",
    "Discontinued",
    "Actual Image (Yes/No)",
)


def _feature_columns() -> tuple[str, ...]:
    return tuple(f"ITEM_FEATURES_{i}" for i in range(1, MAX_FEATURES + 1))


def _attribute_columns() -> tuple[str, ...]:
    out: list[str] = []
    for i in range(1, MAX_ATTRIBUTES + 1):
        out.extend((f"ATTRIBUTE_LABEL {i}", f"ATTRIBUTE_VALUE {i}", f"ATTRIBUTE_UOM {i}"))
    return tuple(out)


DELIVERY_COLUMNS: tuple[str, ...] = (
    _HEAD_COLUMNS
    + _feature_columns()
    + _MID_COLUMNS
    + _attribute_columns()
    + _TAIL_COLUMNS
)

_COLUMN_SET = frozenset(DELIVERY_COLUMNS)

# Character limits from the content guidelines. Enforced by the description
# builders; kept here so the writer and the scorer read the same numbers.
CHAR_LIMITS: dict[str, tuple[int | None, int | None]] = {
    # column: (min, max)
    "INVOICE_DESC": (None, 40),
    "MOBILE_DESC": (60, 80),
    "SHORT_DESC": (None, 200),
    "LONG_DESC1": (None, 1000),
}

# Columns that must be uppercase in the delivered file.
UPPERCASE_COLUMNS: frozenset[str] = frozenset({"INVOICE_DESC"})


class UnknownColumnError(KeyError):
    """Raised when a caller names a column the delivery format does not have."""


@dataclass(frozen=True)
class Cell:
    """One populated column, with where it came from."""

    value: str
    source: str
    confidence: float = 1.0


@dataclass
class DeliveryRow:
    """One product, on its way to becoming a 252-column CSV row.

    Callers only touch the columns they can actually fill. Everything else
    renders empty, and ``withheld`` explains the deliberate blanks.
    """

    cells: dict[str, Cell] = field(default_factory=dict)
    withheld: dict[str, str] = field(default_factory=dict)
    _attribute_slot: int = 1
    _feature_slot: int = 1

    # -- writing -----------------------------------------------------------

    def set(
        self,
        column: str,
        value: str | None,
        *,
        source: str,
        confidence: float = 1.0,
    ) -> None:
        """Populate one column. An empty value is a no-op, not a blank cell."""
        if column not in _COLUMN_SET:
            raise UnknownColumnError(column)
        text = (value or "").strip()
        if not text:
            return
        if column in UPPERCASE_COLUMNS:
            text = text.upper()
        self.cells[column] = Cell(value=text, source=source, confidence=confidence)
        # A column that now carries a value is no longer withheld.
        self.withheld.pop(column, None)

    def withhold(self, column: str, reason: str) -> None:
        """Record that a column was left blank on purpose, and why."""
        if column not in _COLUMN_SET:
            raise UnknownColumnError(column)
        if column in self.cells:
            return
        self.withheld[column] = reason

    def set_attribute(
        self,
        label: str,
        value: str | None,
        uom: str | None = None,
        *,
        source: str,
        confidence: float = 1.0,
        slot: int | None = None,
    ) -> int | None:
        """Fill the next ``ATTRIBUTE_LABEL/VALUE/UOM`` triple.

        The ground-truth rows keep a label in sequence even when its value is
        unknown (``Model`` with an empty value), because the attribute order is
        the category's, not the product's. So a label alone still claims a slot.
        Returns the slot used, or None when all 50 are spoken for.
        """
        index = slot if slot is not None else self._attribute_slot
        if index > MAX_ATTRIBUTES:
            return None
        self.set(f"ATTRIBUTE_LABEL {index}", label, source=source, confidence=confidence)
        self.set(f"ATTRIBUTE_VALUE {index}", value, source=source, confidence=confidence)
        self.set(f"ATTRIBUTE_UOM {index}", uom, source=source, confidence=confidence)
        if slot is None:
            self._attribute_slot = index + 1
        return index

    def set_features(
        self,
        features: list[str],
        *,
        source: str,
        confidence: float = 1.0,
    ) -> int:
        """Fill ITEM_FEATURES_n from the next free slot. Returns how many landed."""
        written = 0
        for text in features:
            if self._feature_slot > MAX_FEATURES:
                break
            self.set(
                f"ITEM_FEATURES_{self._feature_slot}",
                text,
                source=source,
                confidence=confidence,
            )
            self._feature_slot += 1
            written += 1
        return written

    # -- reading -----------------------------------------------------------

    def get(self, column: str) -> str:
        cell = self.cells.get(column)
        return cell.value if cell else ""

    def to_row(self) -> dict[str, str]:
        """Flatten to a plain column → value mapping, blanks included."""
        return {column: self.get(column) for column in DELIVERY_COLUMNS}

    def provenance(self) -> dict[str, dict[str, object]]:
        """Per-column source and confidence, for the UI's evidence panel."""
        return {
            column: {"source": cell.source, "confidence": cell.confidence}
            for column, cell in self.cells.items()
        }

    def filled_count(self) -> int:
        return len(self.cells)

    def coverage(self) -> float:
        """Share of the 252 columns carrying a value."""
        return len(self.cells) / len(DELIVERY_COLUMNS)


# ---------------------------------------------------------------------------
# CSV writing
# ---------------------------------------------------------------------------

# A cell opening with one of these is always read as a formula, and none of
# them is a legitimate opening character for catalogue text.
_FORMULA_LEAD = ("=", "@", "\t", "\r")

# `+` and `-` are a different case. This feed is full of values that legitimately
# open with a sign — `-- Unbranded --` fills all three brand columns on nearly
# every row, and any fractional dimension can start `-1/2 in` — and the
# ground-truth delivery file writes them bare. Prefixing those corrupts real
# data on every row to defend against a shape that is not there, so a signed
# cell is escaped only when the rest of it also carries formula syntax
# (`-2+3+cmd|'/c calc'!A0`, `+SUM(A1)`, a DDE marker).
_SIGN_LEAD = ("+", "-")
_FORMULA_BODY = re.compile(r"[=|!()]|\bcmd\b|\bDDE\b", re.I)


def csv_cell(value: str | None) -> str:
    """Neutralise spreadsheet formula injection without altering real text."""
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_LEAD):
        return "'" + text
    if text.startswith(_SIGN_LEAD) and _FORMULA_BODY.search(text):
        return "'" + text
    return text


def render_delivery_csv(rows: list[DeliveryRow]) -> str:
    """Render rows as the 252-column delivery CSV, header first.

    Rows end with a bare `\\n`. Returning CRLF here would corrupt the file for
    any caller that writes the string in text mode on Windows — Python would
    translate the `\\n` again and emit `\\r\\r\\n`, which readers see as a blank
    row between every record. `\\n` survives both `Path.write_text` (which
    yields CRLF on Windows) and `.encode()` + binary write, and Excel reads
    either. See `render_delivery_csv_bytes` for the exact-bytes path.
    """
    buffer = StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=list(DELIVERY_COLUMNS),
        extrasaction="ignore",
        lineterminator="\n",
    )
    writer.writeheader()
    for row in rows:
        flat = row.to_row()
        writer.writerow({column: csv_cell(flat[column]) for column in DELIVERY_COLUMNS})
    return buffer.getvalue()


def render_delivery_csv_bytes(rows: list[DeliveryRow]) -> bytes:
    """The delivery CSV as UTF-8 bytes — the safe path for writing a file."""
    return render_delivery_csv(rows).encode("utf-8")
