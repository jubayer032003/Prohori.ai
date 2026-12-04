"""Persist bounded agent sessions and runtime controls."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261204_0007"
down_revision = "20261204_0006"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "agent_control",
        sa.Column("id", sa.String(20), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
    )
    op.create_table(
        "agent_sessions",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "incident_id",
            sa.String(100),
            sa.ForeignKey("incidents.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "investigation_id", sa.String(100), sa.ForeignKey("investigations.id"), nullable=False
        ),
        sa.Column("state", sa.String(30), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deadline", sa.DateTime(timezone=True)),
        sa.Column("lease", sa.String(40)),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("data", JSONB(), nullable=False),
    )
    op.create_index("ix_agent_sessions_state", "agent_sessions", ["state"])


def downgrade():
    op.drop_table("agent_sessions")
    op.drop_table("agent_control")
