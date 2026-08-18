"""Optional reference-workbook loader.

The Unilog pack ships six xlsx/docx reference files. They are not in this repo,
so every vocabulary module carries a compact built-in table. Drop the real
workbooks into `seed_data/reference/` and the matching table is replaced at
import time — no code change.

Nothing here raises. A missing file, a missing `openpyxl`, a corrupt sheet or an
unexpected layout all fall back to the built-in table, because a thin
vocabulary is recoverable and a crashed pipeline is not.

The brief warns these sheets are messy — merged cells, multi-row headers, notes
parked in stray columns, and `Decimal_Fraction` laid out as four side-by-side
Fraction|Decimal blocks rather than one. `read_sheet` therefore hunts for the
header row instead of assuming row 1.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)

REFERENCE_DIR = Path(__file__).resolve().parents[3] / "seed_data" / "reference"

# Logical name → the filename the client ships it under.
REFERENCE_FILES: dict[str, str] = {
    "manufacturers": "UniCat_Manufacturer_and_Brand_List.xlsx",
    "lov": "Unicat_Lov_v1_0_Updated_With_Remarks.xlsx",
    "uom": "Unilog_Master_UOM_Standards_Abbreviations_and_Terms.xlsx",
    "fractions": "Decimal_Fraction.xlsx",
    "faucets": "FAUCETS_LOV.xlsx",
    "fittings": "Fittings_LOV.xlsx",
}


def reference_path(name: str) -> Path | None:
    """Where a reference workbook would live, if it is there at all."""
    filename = REFERENCE_FILES.get(name)
    if filename is None:
        return None
    path = REFERENCE_DIR / filename
    return path if path.is_file() else None


@lru_cache(maxsize=1)
def _openpyxl():  # pragma: no cover - import shim
    try:
        import openpyxl

        return openpyxl
    except ImportError:
        logger.info("openpyxl not installed; using built-in vocabularies")
        return None


def available(name: str) -> bool:
    return reference_path(name) is not None and _openpyxl() is not None


def read_sheet(
    name: str,
    *,
    sheet: str | int = 0,
    required_headers: tuple[str, ...] = (),
    max_header_scan: int = 10,
) -> list[dict[str, str]]:
    """Read one sheet as a list of row dicts, or `[]` when unavailable.

    Finds the header row by scanning the first `max_header_scan` rows for one
    containing every name in `required_headers` (case-insensitive). With no
    `required_headers`, the first row holding two or more non-empty cells wins.
    """
    path = reference_path(name)
    openpyxl = _openpyxl()
    if path is None or openpyxl is None:
        return []

    try:
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        worksheet = book[sheet] if isinstance(sheet, str) else book.worksheets[sheet]
        rows = [
            ["" if cell is None else str(cell).strip() for cell in row]
            for row in worksheet.iter_rows(values_only=True)
        ]
        book.close()
    except Exception:  # pragma: no cover - depends on a file we don't ship
        logger.warning("Could not read reference workbook %s", path, exc_info=True)
        return []

    header_index = _find_header(rows, required_headers, max_header_scan)
    if header_index is None:
        return []

    headers = rows[header_index]
    out: list[dict[str, str]] = []
    for row in rows[header_index + 1 :]:
        if not any(cell for cell in row):
            continue
        record = {
            header: (row[i] if i < len(row) else "")
            for i, header in enumerate(headers)
            if header
        }
        out.append(record)
    return out


def _find_header(
    rows: list[list[str]],
    required_headers: tuple[str, ...],
    max_scan: int,
) -> int | None:
    wanted = {h.casefold() for h in required_headers}
    for index, row in enumerate(rows[:max_scan]):
        present = {cell.casefold() for cell in row if cell}
        if wanted:
            if wanted.issubset(present):
                return index
        elif len(present) >= 2:
            return index
    return None
