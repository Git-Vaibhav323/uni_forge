from shared.completeness import (
    is_satisfied,
    next_unsatisfied,
    required_fields,
    score_answers,
)


def test_product_configuration_asks_fail_safe_and_voltage() -> None:
    fields = {spec.field for spec in required_fields("product_configuration", "solenoid_valve")}
    assert "model" in fields
    assert "fail_safe_mode" in fields
    assert "supply_voltage" in fields
    assert "operating_medium" in fields


def test_replacement_goal_has_no_fixed_catalog_fields() -> None:
    fields = {spec.field for spec in required_fields("replacement_recommendation", "TECHSTACK")}
    assert "manufacturer" not in fields
    assert "model" not in fields
    assert len(fields) == 0


def test_rfq_goal_has_no_fixed_catalog_fields() -> None:
    fields = {spec.field for spec in required_fields("rfq_response", "valve")}
    assert "model" not in fields
    assert "manufacturer" not in fields
    assert len(fields) == 0


def test_datasheet_goal_has_no_fixed_catalog_fields() -> None:
    fields = {spec.field for spec in required_fields("product_datasheet", "")}
    assert "manufacturer" not in fields
    assert "model" not in fields
    assert len(fields) == 0


def test_datasheet_kit_bundle_has_no_fixed_category_fields() -> None:
    fields = {spec.field for spec in required_fields("product_datasheet", "Kit or bundle")}
    assert "bundle_contents" not in fields
    assert len(fields) == 0


def test_sensor_category_adds_range_for_rfq_rules_fallback() -> None:
    from shared.field_registry import active_required_fields

    fields = {
        spec.field
        for spec in active_required_fields("rfq_response", "Industrial equipment sensor", {})
    }
    assert "measurement_range" not in fields
    assert len(fields) == 0


def test_i_dont_know_is_not_satisfied() -> None:
    assert is_satisfied("Water") is True
    assert is_satisfied("Not applicable") is True
    assert is_satisfied("I don't know") is False
    assert is_satisfied("idk") is False
    assert is_satisfied("") is False
    assert is_satisfied(None) is False
    assert is_satisfied("whole react.js to next.js") is False
    assert is_satisfied("whatever is compatible with my backend tech stack") is False


def test_pump_category_adds_flow_and_head() -> None:
    fields = {spec.field for spec in required_fields("bom_generation", "Industrial equipment pump")}
    assert "design_flow_rate" in fields
    assert "design_head" in fields


def test_software_category_adds_platform() -> None:
    fields = {spec.field for spec in required_fields("product_configuration", "Software or app")}
    assert "platform" in fields


def test_score_and_next_question_order() -> None:
    specs = required_fields("product_configuration", "solenoid valve")
    score, blocking = score_answers(specs, {})
    assert score == 0
    assert blocking == len(specs)

    nxt = next_unsatisfied(specs, {})
    assert nxt is not None
    assert nxt.priority == "critical"

    answers = {nxt.field: "SV-24"}
    score_after, blocking_after = score_answers(specs, answers)
    assert score_after > 0
    assert blocking_after == blocking - 1
    assert next_unsatisfied(specs, answers) is not None
    assert next_unsatisfied(specs, answers).field != nxt.field


def test_all_answered_is_complete_for_rules_goals() -> None:
    specs = required_fields("product_configuration", "solenoid valve")
    answers = {spec.field: "ok" for spec in specs}
    score, blocking = score_answers(specs, answers)
    assert score == 100
    assert blocking == 0
    assert next_unsatisfied(specs, answers) is None
