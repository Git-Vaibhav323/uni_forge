"""Turn a raw catalogue feed into the 252-column delivery CSV.

The whole challenge, on the command line and with no services running:

    python scripts/build_delivery.py
    python scripts/build_delivery.py --input feed.csv --output delivered.csv
    python scripts/build_delivery.py --limit 50 --verify-sources

`--verify-sources` fetches each manufacturer's site to confirm a real product
page before filling `MFR URL`. It is off by default because it makes one HTTP
request per row.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Brand names carry ® and ™, and the Windows console is cp1252 by default.
# Without this, printing a summary line raises UnicodeEncodeError.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from shared.catalog_parser import parse_catalog_csv  # noqa: E402
from shared.delivery_format import render_delivery_csv_bytes  # noqa: E402
from shared.enrichment import enrich_parts  # noqa: E402
from shared.llm_ranker import LlmSettings  # noqa: E402

DEFAULT_INPUT = REPO_ROOT / "seed_data" / "Unihack_ Sample Dataset - Input.csv"
DEFAULT_OUTPUT = REPO_ROOT / "seed_data" / "delivery_output.csv"


def _llm_from_env() -> LlmSettings | None:
    """Use the configured provider when one is set, otherwise rules only."""
    import os

    # Importing this reads backend/.env into the environment.
    import shared.load_env  # noqa: F401

    provider = (os.environ.get("LLM_PROVIDER") or "off").strip().lower()
    api_key = os.environ.get("LLM_API_KEY") or None
    model = os.environ.get("LLM_MODEL") or None
    settings = LlmSettings(provider=provider, api_key=api_key, model=model)
    return settings if settings.enabled else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--limit", type=int, default=0, help="only the first N rows")
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="let the configured LLM classify rows the rules cannot place",
    )
    parser.add_argument(
        "--verify-sources",
        action="store_true",
        help="fetch manufacturer sites to verify MFR URL (one request per row)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="parallel rows while verifying sources (I/O-bound; try 16)",
    )
    args = parser.parse_args()

    if not args.input.is_file():
        print(f"Input not found: {args.input}", file=sys.stderr)
        return 1

    parts = parse_catalog_csv(args.input.read_bytes(), filename=args.input.name)
    if args.limit:
        parts = parts[: args.limit]

    llm = _llm_from_env() if args.use_llm else None
    if args.use_llm and llm is None:
        print("No LLM configured (LLM_PROVIDER/LLM_API_KEY); using rules only.", file=sys.stderr)

    # Batched so LLM classification costs a handful of calls, not one per row.
    enriched_parts = enrich_parts(
        parts,
        llm=llm,
        verify_sources=args.verify_sources,
        max_workers=args.workers,
    )

    statuses: Counter[str] = Counter()
    rows = []
    source_unavailable = 0
    for enriched in enriched_parts:
        statuses[enriched.status] += 1
        source_unavailable += 1 if enriched.source_unavailable else 0
        rows.append(enriched.row)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(render_delivery_csv_bytes(rows))

    print(f"{len(rows)} rows → {args.output}")
    for status, count in statuses.most_common():
        print(f"  {status:14} {count:5}  ({100 * count / len(rows):.1f}%)")

    # A fetch provider that cannot run is a configuration failure, not a
    # finding about the catalogue. Saying so here is what stops a run from
    # looking successful while every source column is silently blank.
    if source_unavailable:
        print(
            f"\nWARNING: source verification could not run for {source_unavailable} "
            f"of {len(rows)} rows — MFR URL is blank because nothing was checked, "
            "not because no page exists. Check WEB_FETCH_PROVIDER in backend/.env.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
