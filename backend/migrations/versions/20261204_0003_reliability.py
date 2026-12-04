"""Persist immutable reliability evaluations and their evidence relationships."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261204_0003"
down_revision = "20261204_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reliability_evaluations",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("service_id", sa.String(100), sa.ForeignKey("services.id"), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("result", JSONB(), nullable=False),
    )
    op.create_index(
        "ix_reliability_evaluations_service_id", "reliability_evaluations", ["service_id"]
    )
    op.create_index(
        "ix_reliability_evaluations_evaluated_at", "reliability_evaluations", ["evaluated_at"]
    )
    op.create_table(
        "reliability_evaluation_evidence",
        sa.Column(
            "evaluation_id",
            sa.String(100),
            sa.ForeignKey("reliability_evaluations.id"),
            primary_key=True,
        ),
        sa.Column("evidence_id", sa.String(100), sa.ForeignKey("evidence.id"), primary_key=True),
    )
    op.create_index(
        "ix_observations_service_kind_time",
        "observations",
        ["service_id", "observation_type", "observed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_observations_service_kind_time", table_name="observations")
    op.drop_table("reliability_evaluation_evidence")
    op.drop_table("reliability_evaluations")
