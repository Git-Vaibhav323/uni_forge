from __future__ import annotations

from shared.replacement_fulfillment import (
    build_requirement_profile,
    build_tech_candidates,
    enrich_tech_replacement_parts,
    _compatibility_matrix,
)
from shared.llm_ranker import LlmSettings


def test_profile_infers_react_to_nextjs_migration() -> None:
    profile = build_requirement_profile(
        answers={
            "existing_part_number": "React.js",
            "reason_for_replacement": "Security",
            "replacement_product_name": "whole react.js to next.js",
        },
        requirement_text="Migrate frontend from React.js to Next.js",
        document_excerpt="Backend: Node.js, TypeScript, WebSocket, WebRTC, JWT, AWS SSR",
    )
    assert profile.incumbent.lower().startswith("react")
    assert profile.target == "Next.js"
    assert profile.reason == "Security"
    assert "nodejs" in profile.stack_requirements
    assert "typescript" in profile.stack_requirements


def test_profile_infers_nextjs_from_react_and_security_only() -> None:
    profile = build_requirement_profile(
        answers={
            "installed_frontend_framework_version": "React.js",
            "reason_for_replacement": "Security",
            "replacement_product_part_number": "compatible with backend stack",
        },
        requirement_text="frontend Unitalks migration",
        document_excerpt="Node.js TypeScript WebSocket WebRTC JWT AWS SSR API",
    )
    assert profile.incumbent.lower().startswith("react")
    assert profile.target == "Next.js"
    assert profile.reason == "Security"


def test_build_tech_candidates_produces_two_nextjs_rows() -> None:
    profile = build_requirement_profile(
        answers={"reason_for_replacement": "Security"},
        requirement_text="Replace React.js with Next.js",
    )
    parts = build_tech_candidates(profile)
    assert len(parts) == 2
    assert all("NEXT" in part.mfg_part_num for part in parts)
    assert parts[0].part_manuf == "Vercel Inc"


def test_rule_enrichment_populates_delivery_columns() -> None:
    profile = build_requirement_profile(
        answers={"existing_part_number": "React.js", "reason_for_replacement": "Security"},
        requirement_text="React.js to Next.js with Node.js backend",
    )
    parts = build_tech_candidates(profile)
    enriched = enrich_tech_replacement_parts(
        parts,
        profile,
        llm=LlmSettings(provider="off", api_key=None),
    )
    assert len(enriched) == 2
    primary = enriched[0]
    assert primary.row.get("MANUFACTURER_NAME") == "Vercel Inc"
    assert primary.row.get("MFR URL") == "https://nextjs.org/docs"
    assert primary.row.get("MANUFACTURER_PART_NUMBER")
    assert primary.coverage() > 0.1


def test_compatibility_matrix_marks_stack_requirements() -> None:
    profile = build_requirement_profile(
        answers={},
        requirement_text="Next.js must support websocket and webrtc",
    )
    matrix = _compatibility_matrix(profile)
    assert any("websocket" in row.requirement.lower() for row in matrix)
    assert any(row.status == "partial" for row in matrix)
