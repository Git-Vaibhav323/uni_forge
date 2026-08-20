"""Batched classification — the path a thousand-row feed actually takes."""

from __future__ import annotations

import json

import pytest

from shared.catalog_parser import normalize_catalog_row
from shared.enrichment import enrich_parts
from shared.enrichment.classify import LLM_BATCH_SIZE, classify_many
from shared.llm_ranker import LlmSettings

DISHWASHER_PATH = (
    "Appliances & Consumer Electronics>Kitchen Appliances>Built-In Dishwashers"
)
LLM = LlmSettings(provider="gemini", api_key="k")


def _part(mpn: str, desc: str):
    part = normalize_catalog_row(
        2,
        {
            "Mfg_Part_Num": mpn,
            "Part_Desc": desc,
            "E1_Brand": "-- Unbranded --",
            "Unilog_Brand": "-- No Unilog Brand --",
            "DIB_Brand": "-- No DIB Brand --",
            "Part_Manuf": "-",
        },
    )
    assert part is not None
    return part


def test_rules_only_needs_no_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every description the rules can place must cost zero calls."""
    calls = 0

    def _count(*args: object, **kwargs: object) -> str:
        nonlocal calls
        calls += 1
        return ""

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _count)

    results = classify_many(
        ["PDSH4816AF Dishwasher SS", "564922 60W Led BA11 50k 3pk"], llm=LLM
    )

    assert calls == 0
    assert all(result is not None for result in results)
    assert all(result.source == "rules" for result in results if result)


def test_only_the_leftovers_are_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def _fake(prompt: str, llm: LlmSettings, max_tokens: int = 200) -> str:
        seen.append(prompt)
        return json.dumps({"results": [{"n": 1, "classpath": DISHWASHER_PATH}]})

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _fake)

    results = classify_many(
        ["PDSH4816AF Dishwasher SS", "ZX4411 Assorted Sundries"], llm=LLM
    )

    assert len(seen) == 1
    # The classified row must not appear in the prompt at all.
    assert "Assorted Sundries" in seen[0]
    assert "PDSH4816AF" not in seen[0]
    assert results[0] is not None and results[0].source == "rules"
    assert results[1] is not None and results[1].source == "llm"


def test_batches_are_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def _fake(prompt: str, llm: LlmSettings, max_tokens: int = 200) -> str:
        nonlocal calls
        calls += 1
        return json.dumps({"results": []})

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _fake)

    unknown = [f"ZZZ{i} Mystery Widget" for i in range(LLM_BATCH_SIZE * 2 + 1)]
    classify_many(unknown, llm=LLM)

    assert calls == 3


def test_off_list_answers_are_dropped_per_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    """One invented classpath must not poison its neighbours in the batch."""

    def _fake(prompt: str, llm: LlmSettings, max_tokens: int = 200) -> str:
        return json.dumps(
            {
                "results": [
                    {"n": 1, "classpath": "Totally>Made>Up"},
                    {"n": 2, "classpath": DISHWASHER_PATH},
                ]
            }
        )

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _fake)

    results = classify_many(["AAA Mystery One", "BBB Mystery Two"], llm=LLM)

    assert results[0] is None
    assert results[1] is not None
    assert results[1].category.fine == "Dishwashers"


def test_out_of_range_indices_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fake(prompt: str, llm: LlmSettings, max_tokens: int = 200) -> str:
        return json.dumps(
            {"results": [{"n": 99, "classpath": DISHWASHER_PATH}, {"n": 0, "classpath": DISHWASHER_PATH}]}
        )

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _fake)
    assert classify_many(["AAA Mystery One"], llm=LLM) == [None]


def test_malformed_reply_abstains(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "shared.enrichment.classify._call_llm",
        lambda prompt, llm, max_tokens=200: "sorry, I cannot help with that",
    )
    assert classify_many(["AAA Mystery One"], llm=LLM) == [None]


def test_batch_failure_abstains_rather_than_raising(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise(prompt: str, llm: LlmSettings, max_tokens: int = 200) -> str:
        raise RuntimeError("timeout")

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _raise)
    assert classify_many(["AAA Mystery One"], llm=LLM) == [None]


def test_blank_descriptions_are_not_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def _count(prompt: str, llm: LlmSettings, max_tokens: int = 200) -> str:
        nonlocal calls
        calls += 1
        return json.dumps({"results": []})

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _count)
    assert classify_many(["", "   "], llm=LLM) == [None, None]
    assert calls == 0


def test_enrich_parts_matches_per_row_enrichment() -> None:
    """The batch path must produce the same rows as the single-row path."""
    from shared.enrichment import enrich_part

    parts = [
        _part("PDSH4816AF", "PDSH4816AF Dishwasher SS - Display Only"),
        _part("564922", "564922 60W Led BA11 50k 3pk"),
        _part("ZX4411", "ZX4411 Assorted Sundries"),
    ]

    batched = enrich_parts(parts)
    individually = [enrich_part(part) for part in parts]

    assert [e.status for e in batched] == [e.status for e in individually]
    for left, right in zip(batched, individually):
        assert left.row.to_row() == right.row.to_row()


def test_enrich_parts_applies_the_batched_classification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fake(prompt: str, llm: LlmSettings, max_tokens: int = 200) -> str:
        return json.dumps({"results": [{"n": 1, "classpath": DISHWASHER_PATH}]})

    monkeypatch.setattr("shared.enrichment.classify._call_llm", _fake)

    [enriched] = enrich_parts([_part("ZX4411", "ZX4411 Assorted Sundries")], llm=LLM)

    assert enriched.row.get("Classpath") == DISHWASHER_PATH
    assert enriched.classification is not None
    assert enriched.classification.source == "llm"
    assert any("model" in note for note in enriched.notes)


def test_enrich_parts_on_an_empty_feed() -> None:
    assert enrich_parts([]) == []
