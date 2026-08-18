from __future__ import annotations

from datetime import datetime, timezone

from shared.db.models import AttributeEvidenceRow, AttributeRow
from shared.question_filter import field_needs_user_input, prioritized_open_fields


def _attr(name: str, *, status: str = "known", raw: str = "Acme") -> AttributeRow:
    return AttributeRow(
        id=f"attr-{name}",
        project_id="prj-qf",
        name=name,
        raw_value=raw,
        normalized_value=raw,
        unit=None,
        confidence=0.9,
        status=status,
        risk_level="low",
        updated_at=datetime.now(timezone.utc),
    )


def _ev(attr_id: str, *, doc: str = "datasheet.pdf", quote: str = "Model: X") -> AttributeEvidenceRow:
    return AttributeEvidenceRow(
        id=f"ev-{attr_id}",
        attribute_id=attr_id,
        document_id="doc-1",
        document_name=doc,
        document_type="pdf",
        page=1,
        quote=quote,
        value="X",
        unit=None,
    )


def test_verified_field_with_citation_does_not_need_input() -> None:
    attr = _attr("model", status="verified")
    assert not field_needs_user_input(
        "model",
        goal="product_datasheet",
        category="valve",
        attr=attr,
        evidence=[_ev(attr.id)],
    )


def test_unverified_field_needs_input() -> None:
    attr = _attr("supply_voltage", status="unverified", raw="24V")
    assert field_needs_user_input(
        "supply_voltage",
        goal="product_configuration",
        category="valve",
        attr=attr,
        evidence=[_ev(attr.id)],
    )


def test_missing_critical_field_needs_input() -> None:
    attr = _attr("supply_voltage", status="missing", raw="")
    assert field_needs_user_input(
        "supply_voltage",
        goal="product_configuration",
        category="valve",
        attr=attr,
        evidence=[],
    )


def test_prioritized_open_fields_skips_established() -> None:
    model = _attr("model", status="verified")
    voltage = _attr("supply_voltage", status="unverified", raw="24V")
    ev_map = {
        model.id: [_ev(model.id)],
        voltage.id: [_ev(voltage.id, quote="24V DC")],
    }
    names = prioritized_open_fields(
        goal="product_configuration",
        category="valve",
        attrs=[model, voltage],
        evidence_by_attr=ev_map,
    )
    assert names == ["supply_voltage"]
