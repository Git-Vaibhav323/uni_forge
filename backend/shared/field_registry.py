"""Central field registry — dynamic fields from adaptive questions + rules fallback."""

from __future__ import annotations

from shared.completeness import GOAL_FIELDS, RequiredField, _select
from shared.conditional_rules import CONDITIONAL_RULES

EXTRA_FIELDS: dict[str, RequiredField] = {
    "hazardous_area_class": _select(
        "hazardous_area_class",
        "What hazardous-area classification applies (e.g. Zone 1, Div 2)?",
        "Enclosure and cert selection depend on the area class.",
        "critical",
        "Zone 0",
        "Zone 1",
        "Zone 2",
        "Div 1",
        "Div 2",
        "Not classified",
    ),
    "max_temperature": RequiredField(
        field="max_temperature",
        text="What maximum fluid or ambient temperature must the product handle?",
        why_asked="Steam and chemical service need explicit temperature limits.",
        priority="critical",
    ),
    "chemical_compatibility": RequiredField(
        field="chemical_compatibility",
        text="Which chemical(s) will contact wetted parts?",
        why_asked="Seal and body material must be checked against the chemical.",
        priority="critical",
    ),
    "return_spring_required": _select(
        "return_spring_required",
        "Is a return spring required for fail-open operation?",
        "Normally-open actuators need a defined return mechanism.",
        "high",
        "Yes — spring return",
        "No — external force",
        "Not applicable",
    ),
    "site_access_requirements": RequiredField(
        field="site_access_requirements",
        text="What site access, permits, or shutdown windows apply?",
        why_asked="Field installs fail when access constraints are discovered late.",
        priority="high",
    ),
    "deployment_region": RequiredField(
        field="deployment_region",
        text="Which region or data residency applies for cloud deployment?",
        why_asked="Cloud datasheets must state where the service runs.",
        priority="high",
    ),
    "integration_requirements": RequiredField(
        field="integration_requirements",
        text="What system, protocol, or API must this integrate with?",
        why_asked="Interface specs cannot be inferred from the product name alone.",
        priority="critical",
    ),
    "existing_interface_detail": RequiredField(
        field="existing_interface_detail",
        text="Describe the existing interface that must be matched (size, thread, signal)?",
        why_asked="Fit-up checks need the incumbent connection spelled out.",
        priority="high",
    ),
    "assembly_instructions_required": _select(
        "assembly_instructions_required",
        "Should the output include step-by-step assembly instructions?",
        "Customer-assembled kits need explicit build order.",
        "high",
        "Yes — full instructions",
        "Yes — summary only",
        "No — pre-assembled",
    ),
    "minimum_performance_target": RequiredField(
        field="minimum_performance_target",
        text="What minimum performance must the replacement achieve?",
        why_asked="Upsizing and obsolescence replacements need a target duty.",
        priority="high",
    ),
}


def _normalise_answer(value: str | None) -> str:
    return (value or "").strip().lower()


def active_required_fields(
    goal: str,
    category: str,
    answers: dict[str, str],
    *,
    asked_fields: frozenset[str] | None = None,
) -> list[RequiredField]:
    """Merge rules fallback schema + adaptive fields already asked + conditionals."""
    from shared.completeness import required_fields

    merged: dict[str, RequiredField] = {
        spec.field: spec for spec in required_fields(goal, category)
    }

    if asked_fields:
        for field_name in asked_fields:
            if field_name not in merged:
                merged[field_name] = RequiredField(
                    field=field_name,
                    text=field_name.replace("_", " ").capitalize(),
                    why_asked="Needed for this job's sourced record.",
                    priority="medium",
                )

    for rule in CONDITIONAL_RULES:
        raw = answers.get(rule.when_field)
        if raw is None:
            continue
        if _normalise_answer(raw) not in rule.when_values:
            continue
        for field_name in rule.require_fields:
            extra = EXTRA_FIELDS.get(field_name)
            if extra is not None:
                merged.setdefault(field_name, extra)

    return list(merged.values())
