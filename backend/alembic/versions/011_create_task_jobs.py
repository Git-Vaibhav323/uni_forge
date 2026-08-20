"""create task_jobs table so long operations run off the request path

Revision ID: 011
Revises: 010
Create Date: 2026-08-19

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "task_jobs",
        sa.Column("id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False, server_default="queued"),
        sa.Column("note", sa.String(length=255), nullable=True),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_task_jobs_project_id", "task_jobs", ["project_id"])
    op.create_index("ix_task_jobs_state", "task_jobs", ["state"])
    # The hot query is "is there already one of these running for this job?",
    # which is what stops a second click starting a second extraction.
    op.create_index(
        "ix_task_jobs_project_kind_state", "task_jobs", ["project_id", "kind", "state"]
    )


def downgrade() -> None:
    op.drop_index("ix_task_jobs_project_kind_state", table_name="task_jobs")
    op.drop_index("ix_task_jobs_state", table_name="task_jobs")
    op.drop_index("ix_task_jobs_project_id", table_name="task_jobs")
    op.drop_table("task_jobs")
