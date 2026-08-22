"""create user_profiles table; add projects.user_id (auth)

Revision ID: 012
Revises: 011
Create Date: 2026-08-22

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_profiles",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("avatar_url", sa.String(length=2048), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # Nullable: rows created before auth existed have no owner and stay
    # reachable by any authenticated user rather than becoming orphaned.
    op.add_column("projects", sa.Column("user_id", sa.String(length=64), nullable=True))
    op.create_index("ix_projects_user_id", "projects", ["user_id"])
    op.create_foreign_key(
        "fk_projects_user_id_user_profiles",
        "projects",
        "user_profiles",
        ["user_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_projects_user_id_user_profiles", "projects", type_="foreignkey")
    op.drop_index("ix_projects_user_id", table_name="projects")
    op.drop_column("projects", "user_id")
    op.drop_table("user_profiles")
