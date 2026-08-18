"""What each deliverable goal needs — context for adaptive question planning.

These are output requirements, not a fixed question catalog. The adaptive
planner reads uploaded sources and asks only about gaps between what the files
contain and what this goal must publish.
"""

from __future__ import annotations

GOAL_OUTPUT_BRIEFS: dict[str, str] = {
    "product_datasheet": (
        "A product datasheet that states identity (who makes it, model/SKU), "
        "the headline ratings or specs a buyer needs, operating context, "
        "inclusions/scope of supply, and any limits — each fact tied to a source. "
        "Do not ask for fields already clearly stated in the uploaded files."
    ),
    "product_configuration": (
        "A verified configuration record: identity, power/input, interfaces, "
        "fail-safe behaviour, and governing limits — everything needed to issue "
        "a safe configuration without guessing."
    ),
    "installation_package": (
        "Install instructions backed by facts: prerequisites on site, orientation, "
        "power/access, tools, commissioning checks — derived from sources where possible."
    ),
    "replacement_recommendation": (
        "A replacement product record: identify the installed part, why it must change, "
        "select concrete substitute product(s) with manufacturer, part number, brand, "
        "source URLs, and structured catalog attributes (252-column delivery format). "
        "Engineering analysis supports selection but the deliverable is the product record."
    ),
    "rfq_response": (
        "An RFQ response mapped to the customer's ask: requirement, quantity, "
        "delivery constraints, and quotable specs — nothing invented beyond sources."
    ),
    "technical_quotation": (
        "A commercial quote with identity, quantity, delivery terms, and priced specs "
        "that are sourced or confirmed by the operator."
    ),
    "bom_generation": (
        "A bill of materials: application, quantities, and resolved line items with "
        "components named from evidence — gaps flagged, not filled in."
    ),
}


def goal_output_brief(goal: str) -> str:
    return GOAL_OUTPUT_BRIEFS.get(
        goal,
        "A complete, sourced record for this job — gaps documented, nothing invented.",
    )
