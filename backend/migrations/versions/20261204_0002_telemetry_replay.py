"""Add durable telemetry replay sessions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261204_0002"
down_revision = "20261204_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "replay_sessions",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("scenario_id", sa.String(100), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False, unique=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("manifest_checksum", sa.String(128), nullable=False),
        sa.Column("checkpoint", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("emitted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_error", sa.Text()),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
    )
    op.create_index("ix_replay_sessions_scenario_id", "replay_sessions", ["scenario_id"])
    op.create_index("ix_replay_sessions_status", "replay_sessions", ["status"])


def downgrade() -> None:
    op.drop_table("replay_sessions")
