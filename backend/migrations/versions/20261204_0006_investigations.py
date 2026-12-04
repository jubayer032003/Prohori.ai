"""Persist durable investigation intents, leases and review projections."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261204_0006"
down_revision = "20261204_0005"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "investigations",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "incident_id",
            sa.String(100),
            sa.ForeignKey("incidents.id"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "evaluation_id",
            sa.String(100),
            sa.ForeignKey("reliability_evaluations.id"),
            nullable=False,
        ),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("lease", sa.String(40)),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
    )


def downgrade():
    op.drop_table("investigations")
