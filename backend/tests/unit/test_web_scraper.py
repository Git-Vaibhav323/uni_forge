from __future__ import annotations

from unittest.mock import patch

from services.evidence_service.web_scraper import (
    extract_urls_from_text,
    relevance_score,
    scrape_and_validate,
)


def test_extract_urls_deduplicates_and_blocks_social() -> None:
    text = (
        "See https://vendor.com/spec.pdf and https://vendor.com/spec.pdf "
        "and https://twitter.com/vendor/status/1"
    )
    urls = extract_urls_from_text(text)
    assert urls == ["https://vendor.com/spec.pdf"]


def test_relevance_score_high_for_matching_field() -> None:
    text = "Maximum working pressure rating: 150 PSI at 120F ambient temperature"
    score = relevance_score(text, "maximum_pressure")
    assert score >= 0.65


def test_relevance_score_low_for_unrelated_field() -> None:
    text = "Welcome to our corporate blog about sustainability initiatives."
    assert relevance_score(text, "supply_voltage") < 0.65


def test_scrape_and_validate_discards_low_confidence() -> None:
    with patch(
        "services.evidence_service.web_scraper.scrape_url",
        return_value="Welcome to our blog " * 20,
    ):
        assert scrape_and_validate("https://example.com/page", "supply_voltage") is None


def test_scrape_and_validate_accepts_matching_content() -> None:
    body = "Supply voltage: 24 VDC coil rating for model ABC-100. " * 5
    with patch(
        "services.evidence_service.web_scraper.scrape_url",
        return_value=body,
    ):
        result = scrape_and_validate("https://vendor.com/datasheet", "supply_voltage")
    assert result is not None
    assert result.confidence >= 0.65
    assert result.url == "https://vendor.com/datasheet"
