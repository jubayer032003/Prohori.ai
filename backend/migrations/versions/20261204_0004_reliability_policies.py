"""Add active service policy overrides."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "20261204_0004"
down_revision = "20261204_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reliability_policies",
        sa.Column("service_id", sa.String(100), sa.ForeignKey("services.id"), primary_key=True),
        sa.Column("options", JSONB(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("reliability_policies")
