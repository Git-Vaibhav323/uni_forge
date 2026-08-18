"""add delivery-format enrichment columns to catalog_lines

Revision ID: 010
Revises: 009
Create Date: 2026-08-18

`catalog_lines` held brand evaluation only. Enrichment adds the classification
it resolved, the full 252-column delivery payload, and the reasons behind every
column it deliberately left blank — the withheld map is what lets the UI show
"empty because no UNSPSC master data" instead of an unexplained gap.

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("catalog_lines", sa.Column("dept", sa.String(length=128), nullable=True))
    op.add_column("catalog_lines", sa.Column("class_name", sa.String(length=128), nullable=True))
    op.add_column("catalog_lines", sa.Column("fine", sa.String(length=128), nullable=True))
    op.add_column("catalog_lines", sa.Column("classpath", sa.String(length=512), nullable=True))
    op.add_column(
        "catalog_lines", sa.Column("manufacturer_name", sa.String(length=255), nullable=True)
    )
    op.add_column("catalog_lines", sa.Column("brand_name", sa.String(length=255), nullable=True))
    op.add_column(
        "catalog_lines",
        sa.Column("enrichment_status", sa.String(length=32), nullable=False, server_default="unclassified"),
    )
    op.add_column(
        "catalog_lines",
        sa.Column("coverage", sa.Float(), nullable=False, server_default="0"),
    )
    # The full DeliveryRow payload, its per-column provenance, and the
    # deliberate blanks. Text rather than JSONB so the table stays portable to
    # the SQLite the test suite runs on.
    op.add_column("catalog_lines", sa.Column("enriched_json", sa.Text(), nullable=True))
    op.add_column("catalog_lines", sa.Column("provenance_json", sa.Text(), nullable=True))
    op.add_column("catalog_lines", sa.Column("withheld_json", sa.Text(), nullable=True))
    op.add_column("catalog_lines", sa.Column("notes_json", sa.Text(), nullable=True))
    op.create_index("ix_catalog_lines_classpath", "catalog_lines", ["classpath"])
    op.create_index(
        "ix_catalog_lines_enrichment_status", "catalog_lines", ["enrichment_status"]
    )


def downgrade() -> None:
    op.drop_index("ix_catalog_lines_enrichment_status", table_name="catalog_lines")
    op.drop_index("ix_catalog_lines_classpath", table_name="catalog_lines")
    for column in (
        "notes_json",
        "withheld_json",
        "provenance_json",
        "enriched_json",
        "coverage",
        "enrichment_status",
        "brand_name",
        "manufacturer_name",
        "classpath",
        "fine",
        "class_name",
        "dept",
    ):
        op.drop_column("catalog_lines", column)
