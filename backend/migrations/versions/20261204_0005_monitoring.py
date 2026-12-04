"""Add monitoring cursors, durable evaluation jobs and local delivery receipts."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261204_0005"
down_revision = "20261204_0004"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "monitoring_cursor",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("watermark", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_success", sa.DateTime(timezone=True)),
        sa.Column("error", sa.String(100)),
        sa.Column("rejected", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "monitoring_evaluation_job",
        sa.Column("service_id", sa.String(100), sa.ForeignKey("services.id"), primary_key=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("lease_token", sa.String(40)),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("evaluation_id", sa.String(100), sa.ForeignKey("reliability_evaluations.id")),
        sa.Column("error", sa.String(100)),
        sa.Column("policy_options", JSONB(), nullable=False),
    )
    op.create_index(
        "ix_monitoring_job_ready", "monitoring_evaluation_job", ["status", "available_at"]
    )
    op.create_table(
        "local_notification",
        sa.Column("id", sa.String(100), sa.ForeignKey("transactional_outbox.id"), primary_key=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
    )


def downgrade():
    op.drop_table("local_notification")
    op.drop_table("monitoring_evaluation_job")
    op.drop_table("monitoring_cursor")
