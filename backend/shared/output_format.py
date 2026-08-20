"""Choose the primary artifact format per deliverable goal."""

from __future__ import annotations

from typing import Literal

from shared.output_render import RenderContext, render_csv

OutputFormat = Literal["pdf", "csv"]

# The Unilog delivery format: 252 columns wide, one row per product.
#
# This is now the shape of *every* deliverable, not a special case for catalog
# feeds. A job that reads one datasheet and a job that ingests a thousand-row
# feed both hand the client the same schema — which is the point of having a
# delivery contract at all. Rows differ, columns never do.
DELIVERY_FORMAT = "delivery_format"

# Every goal delivers CSV. The PDF renderer is still in the tree
# (`shared/output_pdf.py`) and still tested, but nothing routes to it: a
# narrative PDF cannot carry the 252 columns the contract requires.
CSV_GOALS: frozenset[str] = frozenset(
    {
        "product_configuration",
        "bom_generation",
        "technical_quotation",
        "product_datasheet",
        "installation_package",
        "replacement_recommendation",
        "rfq_response",
        DELIVERY_FORMAT,
    }
)

PDF_GOALS: frozenset[str] = frozenset()


def format_for_goal(goal: str) -> OutputFormat:
    """Always CSV. Kept as a function so the seam survives if that changes."""
    return "csv"


def output_extension(goal: str) -> str:
    return format_for_goal(goal)


def content_type_for_goal(goal: str) -> str:
    if format_for_goal(goal) == "csv":
        return "text/csv; charset=utf-8"
    return "application/pdf"


def output_filename(goal: str, project_id: str) -> str:
    return f"{goal}_{project_id}.{output_extension(goal)}"


def render_artifact(context: RenderContext) -> tuple[bytes, str, str]:
    """Return (body bytes, filename, content type) for the job goal.

    Every goal renders the 252-column delivery format, built from the record
    the QA gate just approved. `render_csv`'s narrow per-goal shapes are still
    exported for tests and for anyone who wants a lean export, but they are no
    longer what a job delivers.
    """
    from shared.delivery_format import render_delivery_csv_bytes
    from shared.record_delivery import delivery_rows_for_record

    rows = delivery_rows_for_record(
        project_name=context.project_name,
        established=context.established,
        withheld=context.withheld,
        catalog_products=context.catalog_products,
    )
    filename = output_filename(context.goal, context.project_id)
    return (
        render_delivery_csv_bytes(rows),
        filename,
        content_type_for_goal(context.goal),
    )
