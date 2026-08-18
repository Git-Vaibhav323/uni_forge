from __future__ import annotations

from shared.risk import (
    critical_fields_for_job,
    requires_review_hold,
)


def test_installation_package_has_no_fixed_catalog_fields() -> None:
    fields = critical_fields_for_job("installation_package", "Software or app")
    assert fields == frozenset()


def test_software_configuration_keeps_platform_as_critical() -> None:
    fields = critical_fields_for_job("product_configuration", "Software or app")
    assert "platform" in fields
    assert "supply_voltage" in fields


def test_industrial_configuration_keeps_plant_fields_critical() -> None:
    fields = critical_fields_for_job("product_configuration", "Industrial equipment valve")
    assert "supply_voltage" in fields
    assert "maximum_pressure" in fields


def test_datasheet_job_critical_fields_follow_adaptive_schema() -> None:
    fields = critical_fields_for_job("product_datasheet", "Software or app")
    assert fields == frozenset()


def test_customer_request_category_has_no_fixed_rfq_fields() -> None:
    assert not requires_review_hold(
        "request_summary",
        "rfq_response",
        "Customer request",
    )


def test_model_is_not_critical_on_adaptive_datasheet_jobs() -> None:
    assert not requires_review_hold(
        "model",
        "product_datasheet",
        "Software or app",
    )


def test_model_is_not_critical_on_rfq_goal_only_jobs():
    assert not requires_review_hold(
        "model",
        "rfq_response",
        "Software or app",
    )
