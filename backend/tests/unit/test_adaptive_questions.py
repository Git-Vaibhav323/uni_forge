from __future__ import annotations

import json
from unittest.mock import patch

from shared.adaptive_questions import AttributeSnapshot, plan_adaptive_question
from shared.llm_ranker import LlmSettings
from shared.question_engine import JobContext


def _ctx(**overrides) -> JobContext:
    base = dict(
        project_id="prj-ad1",
        name="Heater kit",
        goal="product_datasheet",
        category="Kit or bundle",
        document_names=("catalog.csv",),
        evidence_values={"model": "HK-100"},
        conflicting_fields=(),
        user_answers={},
    )
    base.update(overrides)
    return JobContext(**base)


def test_fallback_bootstrap_without_documents() -> None:
    plan = plan_adaptive_question(
        LlmSettings(provider="off", api_key=None),
        _ctx(document_names=(), goal="product_datasheet"),
        excerpts=[],
        attributes=[],
        asked_fields=frozenset(),
        question_count=0,
    )
    assert plan is not None
    assert not plan.complete
    assert plan.spec.field == "output_scope"


def test_replacement_bootstrap_asks_incumbent_part() -> None:
    plan = plan_adaptive_question(
        LlmSettings(provider="off", api_key=None),
        _ctx(goal="replacement_recommendation", category="Appliances"),
        excerpts=[],
        attributes=[],
        asked_fields=frozenset(),
        question_count=0,
    )
    assert plan is not None
    assert plan.spec.field == "existing_part_number"


def test_fallback_asks_about_missing_extracted_field() -> None:
    plan = plan_adaptive_question(
        LlmSettings(provider="off", api_key=None),
        _ctx(),
        excerpts=[],
        attributes=[
            AttributeSnapshot(
                name="maximum_pressure",
                status="missing",
                raw_value="",
                quotes=(),
            )
        ],
        asked_fields=frozenset(),
        question_count=0,
    )
    assert plan is not None
    assert plan.spec.field == "maximum_pressure"
    assert "catalog.csv" in plan.spec.text


def test_llm_plan_parses_document_specific_question() -> None:
    payload = {
        "complete": False,
        "field": "coil_voltage",
        "text": "Your catalog lists HK-100 — what coil voltage should the datasheet state?",
        "whyAsked": "Voltage is required for a publishable datasheet.",
        "priority": "critical",
        "inputType": "text",
    }

    with patch(
        "shared.adaptive_questions.complete_json",
        return_value=json.dumps(payload),
    ):
        plan = plan_adaptive_question(
            LlmSettings(provider="gemini", api_key="test-key"),
            _ctx(),
            excerpts=[
                type("Ex", (), {
                    "document_name": "catalog.csv",
                    "page": 1,
                    "text": "Model HK-100 heater kit",
                })()
            ],
            attributes=[],
            asked_fields=frozenset(),
            question_count=0,
        )

    assert plan is not None
    assert plan.spec.field == "coil_voltage"
    assert "HK-100" in plan.spec.text
