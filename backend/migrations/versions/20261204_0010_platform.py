"""Add durable worker freshness and controller self-heal evidence."""

import sqlalchemy as sa
from alembic import op

revision = "20261204_0010"
down_revision = "20261204_0009"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "platform_worker_heartbeat",
        sa.Column("worker_id", sa.String(40), primary_key=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("platform_worker_heartbeat")
