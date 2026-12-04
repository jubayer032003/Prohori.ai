"""Add scenario_runs table for durable Scenario Lab orchestration."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261205_0011"
down_revision = "20261204_0010"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "scenario_runs",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("scenario_id", sa.String(40), nullable=False, index=True),
        sa.Column("status", sa.String(30), nullable=False, index=True),
        sa.Column("reasoning_mode", sa.String(40), nullable=False),
        sa.Column("replay_session_id", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )


def downgrade():
    op.drop_table("scenario_runs")
