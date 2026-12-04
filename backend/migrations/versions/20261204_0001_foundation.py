"""Initial Phase 1 persistence foundation."""

from alembic import op

from prohori.adapters.persistence.models import Base

revision = "20261204_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
