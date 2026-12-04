"""Persist operational safety proposals."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261204_0008"
down_revision = "20261204_0007"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "safety_proposals",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("incident_id", sa.String(100), sa.ForeignKey("incidents.id"), nullable=False),
        sa.Column("request_key", sa.String(64), nullable=False, unique=True),
        sa.Column("target_key", sa.String(64), nullable=False, index=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
    )


def downgrade():
    op.drop_table("safety_proposals")
