from __future__ import annotations

from shared.catalog_parser import CatalogPart
from shared.replacement_discovery import ReplacementCriteria, rank_catalog_parts


def _part(mpn: str, desc: str, manuf: str = "Acme") -> CatalogPart:
    return CatalogPart(
        row_index=len(mpn),
        mfg_part_num=mpn,
        part_desc=desc,
        e1_brand="",
        unilog_brand="",
        dib_brand="",
        part_manuf=manuf,
        e1_brand_norm=None,
        unilog_brand_norm=None,
        dib_brand_norm=None,
        part_manuf_norm=manuf,
    )


def test_rank_prefers_matching_part_number() -> None:
    parts = [
        _part("ABC-1", "Generic widget"),
        _part("PDSH4816AF", "Dishwasher SS Display Only"),
        _part("XYZ-9", "Other appliance"),
    ]
    criteria = ReplacementCriteria(
        existing_part="PDSH4816AF",
        reason="obsolete dishwasher",
        search_terms=["dishwasher", "display"],
    )
    ranked = rank_catalog_parts(parts, criteria)
    assert ranked[0].mfg_part_num == "PDSH4816AF"


def test_rank_uses_requirement_terms_when_no_exact_part() -> None:
    parts = [
        _part("WDTS7024RZ", "Dishwasher SS Eco Series"),
        _part("PUMP-44", "Centrifugal pump 150 PSI"),
    ]
    criteria = ReplacementCriteria(
        reason="upgrade kitchen appliance to quieter dishwasher",
        search_terms=["dishwasher", "quiet", "kitchen"],
    )
    ranked = rank_catalog_parts(parts, criteria)
    assert ranked[0].mfg_part_num == "WDTS7024RZ"
