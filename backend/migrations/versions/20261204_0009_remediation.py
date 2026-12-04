"""Add isolated target state and authorization-bound remediation Saga state."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261204_0009"
down_revision = "20261204_0008"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "simulated_targets",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("revision", sa.String(64), nullable=False),
        sa.Column("data", JSONB, nullable=False),
    )
    op.create_table(
        "remediation_sagas",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "proposal_id",
            sa.String(100),
            sa.ForeignKey("safety_proposals.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "target_id", sa.String(64), sa.ForeignKey("simulated_targets.id"), nullable=False
        ),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("status", sa.String(40), nullable=False, index=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data", JSONB, nullable=False),
    )


def downgrade():
    op.drop_table("remediation_sagas")
    op.drop_table("simulated_targets")
