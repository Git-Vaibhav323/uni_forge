"""Validate a delivery CSV against the contract and package it as .xlsx.

    python scripts/package_delivery.py --input seed_data/delivery_full_1000.csv

Runs the acceptance checks the delivery contract implies — column parity with
the Expected Output, one row per part number, no test strings, per-row fill
rate — then writes the workbook and prints a QA summary. It never edits the
data to make a check pass: a duplicate part number is reported, not dropped,
because two rows sharing a part number can be two real products (the sample
feed has exactly that) and silently merging them would delete one.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_INPUT = REPO_ROOT / "seed_data" / "delivery_full_1000.csv"
EXPECTED = REPO_ROOT / "seed_data" / "Unihack_ Expected Output - Delivery Format.csv"
SOURCE_FEED = REPO_ROOT / "seed_data" / "Unihack_ Sample Dataset - Input.csv"

# Literal placeholders that must never survive into a delivered file.
#
# Matched against the WHOLE cell, not as a substring: the defect this guards
# against is a scratch value standing in for real content (`Part_Desc` = the
# job name "hola"), and such a value occupies the cell alone. Substring
# matching flagged "Test and Measurement" and "Tools & Equipment>Test &
# Measurement>Electrical Testers" — real taxonomy, not leaked test data — and
# a check that cries wolf on legitimate content gets ignored.
TEST_STRINGS = re.compile(
    r"^\W*(hola|test|todo|lorem(\s+ipsum)?|ipsum|asdf\w*|qwerty|x{3,}|foo|bar|baz"
    r"|dummy|placeholder|sample|temp|tbd|n/?a|none|null|undefined|aaa+|123+)\W*$",
    re.I,
)

# A row this empty is not a delivery, it is a stub. Reported, not shipped
# silently — the caller decides whether to hold it back.
LOW_FILL = 0.30


def _read(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    if not args.input.is_file():
        print(f"Input not found: {args.input}", file=sys.stderr)
        return 1
    out_path = args.output or args.input.with_suffix(".xlsx")

    header, rows = _read(args.input)
    expected_header, _ = _read(EXPECTED)

    print(f"=== Delivery QA — {args.input.name} ===\n")

    # 1. Column parity, in order.
    if header == expected_header:
        print(f"[PASS] Columns: {len(header)}/{len(expected_header)} match Expected Output exactly, in order.")
    else:
        print(f"[FAIL] Columns differ. got={len(header)} expected={len(expected_header)}")
        missing = [c for c in expected_header if c not in header]
        extra = [c for c in header if c not in expected_header]
        if missing:
            print(f"        missing: {missing[:8]}")
        if extra:
            print(f"        unexpected: {extra[:8]}")

    # 2. Row coverage against the source feed.
    _, feed = _read(SOURCE_FEED)
    print(f"[INFO] Rows delivered: {len(rows)}  (source feed: {len(feed)})")

    # 3. Duplicate part numbers — reported with their descriptions so a real
    #    collision can be told apart from a pipeline double-write.
    counts = Counter((r.get("Mfg_Part_Num") or "").strip() for r in rows)
    dupes = {k: v for k, v in counts.items() if k and v > 1}
    if not dupes:
        print("[PASS] Duplicates: no repeated Mfg_Part_Num.")
    else:
        print(f"[HOLD] Duplicates: {len(dupes)} part number(s) appear more than once —")
        for pn, n in list(dupes.items())[:10]:
            descs = [
                (r.get("Part_Desc") or "")[:52]
                for r in rows
                if (r.get("Mfg_Part_Num") or "").strip() == pn
            ]
            same = len(set(descs)) == 1
            verdict = "PIPELINE double-write" if same else "SOURCE data collision (distinct products)"
            print(f"        {pn} x{n} — {verdict}")
            for d in descs:
                print(f"           - {d}")

    # 4. Test strings.
    hits = []
    for i, row in enumerate(rows):
        for col, val in row.items():
            if val and TEST_STRINGS.search(val):
                hits.append((i + 2, col, val[:60]))
    if not hits:
        print("[PASS] Placeholders: no test/placeholder strings found.")
    else:
        print(f"[FAIL] Placeholders: {len(hits)} cell(s) contain test strings —")
        for line, col, val in hits[:10]:
            print(f"        line {line} {col}: {val!r}")

    # 5. Fill rate, benchmarked against the contract's own worked examples.
    #    An absolute threshold is meaningless here: the 252-column schema asks
    #    for GTINs, dimensions and warranty terms that a 6-column feed simply
    #    does not contain. What matters is how the delivery compares to what
    #    the client themselves filled in the Expected Output.
    def fill_of(rs: list[dict[str, str]], cols: list[str]) -> list[float]:
        return [sum(1 for c in cols if (r.get(c) or "").strip()) / len(cols) for r in rs]

    fills = fill_of(rows, header)
    avg = sum(fills) / len(fills) if fills else 0.0
    _, expected_rows = _read(EXPECTED)
    exp_fills = fill_of(expected_rows, expected_header)
    exp_avg = sum(exp_fills) / len(exp_fills) if exp_fills else 0.0

    print(f"[INFO] Fill rate: avg {avg:.1%}, min {min(fills):.1%}, max {max(fills):.1%}")
    print(
        f"[INFO] Expected Output benchmark: avg {exp_avg:.1%} "
        f"across {len(expected_rows)} worked example row(s)"
    )
    low = sum(1 for f in fills if f < LOW_FILL)
    print(f"[INFO] Rows below the {LOW_FILL:.0%} guideline: {low}/{len(rows)}")

    # 6. Evidence-bearing columns — what the enrichment actually sourced.
    print("\n--- Sourced coverage ---")
    for col in (
        "MFR URL", "BRAND_NAME", "MANUFACTURER_NAME", "Classpath",
        "SHORT_DESC", "LONG_DESC1", "Product Image", "UPC",
    ):
        if col in header:
            n = sum(1 for r in rows if (r.get(col) or "").strip())
            print(f"    {col:26} {n:5}/{len(rows)}  ({n / len(rows):.0%})")

    # Attribute slots must be counted across all 50 triplets, not slot 1.
    # Slot order is the category's, so slot 1 is whatever that category lists
    # first ("Series") — usually not the attribute a short feed description
    # happens to state. Judging attribute coverage by slot 1 alone reports 0%
    # for a row that in fact carries a Grit and a Size.
    attr_labels = [c for c in header if c.startswith("ATTRIBUTE_LABEL")]
    attr_values = [c for c in header if c.startswith("ATTRIBUTE_VALUE")]
    with_label = sum(1 for r in rows if any((r.get(c) or "").strip() for c in attr_labels))
    with_value = sum(1 for r in rows if any((r.get(c) or "").strip() for c in attr_values))
    total_values = sum(
        sum(1 for c in attr_values if (r.get(c) or "").strip()) for r in rows
    )
    print(f"    {'rows w/ any ATTR label':26} {with_label:5}/{len(rows)}  ({with_label / len(rows):.0%})")
    print(f"    {'rows w/ any ATTR value':26} {with_value:5}/{len(rows)}  ({with_value / len(rows):.0%})")
    print(f"    {'total ATTR values filled':26} {total_values:5}  ({total_values / len(rows):.1f} per row)")

    # 7. Workbook.
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Delivery Format"
    ws.append(header)
    for row in rows:
        ws.append([row.get(c, "") for c in header])
    ws.freeze_panes = "A2"
    wb.save(out_path)
    size_mb = out_path.stat().st_size / 1_048_576
    print(f"\n[DONE] {len(rows)} rows x {len(header)} cols -> {out_path} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
