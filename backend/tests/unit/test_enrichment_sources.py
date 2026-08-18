from __future__ import annotations

import pytest

from shared.catalog_parser import normalize_catalog_row
from shared.enrichment import enrich_part
from shared.enrichment.sources import (
    EXCLUDED_HOSTS,
    candidate_urls,
    is_manufacturer_host,
    verify_product_page,
)


def test_candidate_urls_are_built_on_the_manufacturer_domain() -> None:
    urls = candidate_urls("dewalt.com", "DCB1104")
    assert urls
    assert all("dewalt.com" in url for url in urls)
    assert all("DCB1104" in url for url in urls)


def test_candidate_urls_escape_the_part_number() -> None:
    urls = candidate_urls("3m.com", "775L/2 Film")
    assert all(" " not in url for url in urls)
    assert any("%2F" in url for url in urls)


def test_no_domain_or_mpn_yields_no_candidates() -> None:
    assert candidate_urls("", "X") == []
    assert candidate_urls("dewalt.com", "") == []


def test_manufacturer_host_accepts_its_own_domain_and_subdomains() -> None:
    assert is_manufacturer_host("https://www.dewalt.com/product/DCB1104", "dewalt.com")
    assert is_manufacturer_host("https://shop.dewalt.com/p/X", "www.dewalt.com")


def test_manufacturer_host_rejects_a_different_domain() -> None:
    assert not is_manufacturer_host("https://www.makita.com/p/X", "dewalt.com")


@pytest.mark.parametrize("host", sorted(EXCLUDED_HOSTS)[:6])
def test_marketplaces_are_never_manufacturer_hosts(host: str) -> None:
    """The sourcing rule excludes marketplaces and distributors outright."""
    assert not is_manufacturer_host(f"https://www.{host}/p/DCB1104", host)


def test_a_verified_page_is_returned() -> None:
    def fetch(url: str) -> tuple[str, str]:
        return ("<html>DCB1104 20V charger</html>", url)

    result = verify_product_page("dewalt.com", "DCB1104", fetch=fetch)
    assert result.found
    assert "dewalt.com" in (result.url or "")


def test_a_page_that_does_not_mention_the_part_is_rejected() -> None:
    """A 200 that is really a search or error page must not become a citation."""

    def fetch(url: str) -> tuple[str, str]:
        return ("<html>Page not found</html>", url)

    result = verify_product_page("dewalt.com", "DCB1104", fetch=fetch)
    assert not result.found
    assert "could be verified" in result.reason
    assert result.checked


def test_a_redirect_onto_a_marketplace_is_rejected() -> None:
    """Landing on Amazon makes it an Amazon citation, whatever we asked for."""

    def fetch(url: str) -> tuple[str, str]:
        return ("<html>DCB1104</html>", "https://www.amazon.com/dp/DCB1104")

    result = verify_product_page("dewalt.com", "DCB1104", fetch=fetch)
    assert not result.found


def test_fetch_failures_are_swallowed_and_reported() -> None:
    def fetch(url: str) -> tuple[str, str]:
        raise RuntimeError("connection refused")

    result = verify_product_page("dewalt.com", "DCB1104", fetch=fetch)
    assert not result.found
    assert result.reason


def test_missing_inputs_abstain_with_a_reason() -> None:
    assert "no manufacturer domain" in verify_product_page(None, "X").reason
    assert "no manufacturer part number" in verify_product_page("dewalt.com", None).reason


def test_pipeline_does_not_touch_the_network_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A bulk enrich must not quietly fire a thousand HTTP requests."""
    called = False

    def _boom(*args: object, **kwargs: object):
        nonlocal called
        called = True
        raise AssertionError("network access during a default enrich")

    monkeypatch.setattr("shared.enrichment.sources.verify_product_page", _boom)

    part = normalize_catalog_row(
        2,
        {
            "Mfg_Part_Num": "DCB1104",
            "Part_Desc": "DCB1104 Dewalt 12V/20V Charger - 4 Amp",
            "E1_Brand": "-- Unbranded --",
            "Unilog_Brand": "-- No Unilog Brand --",
            "DIB_Brand": "-- No DIB Brand --",
            "Part_Manuf": "Black & Decker/dewlt (2585)",
        },
    )
    assert part is not None
    enriched = enrich_part(part)

    assert not called
    assert enriched.row.get("MFR URL") == ""
    assert "MFR URL" in enriched.row.withheld
