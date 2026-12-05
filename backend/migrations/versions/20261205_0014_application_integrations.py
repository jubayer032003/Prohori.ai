"""Add minimal connected_applications and application_api_keys tables."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261205_0014"
down_revision = "20261205_0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "connected_applications",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("service_name", sa.String(120), nullable=False),
        sa.Column(
            "canonical_service_id",
            sa.String(100),
            sa.ForeignKey("services.id"),
            nullable=True,
            unique=True,
        ),
        sa.Column(
            "environment",
            sa.String(40),
            nullable=False,
            server_default="development",
        ),
        sa.Column(
            "integration_type",
            sa.String(40),
            nullable=False,
            server_default="nodejs",
        ),
        sa.Column(
            "slo_target",
            sa.Numeric(6, 5),
            nullable=False,
            server_default="0.999",
        ),
        sa.Column(
            "latency_threshold_ms",
            sa.Integer(),
            nullable=False,
            server_default="500",
        ),
        sa.Column(
            "error_rate_alert_threshold",
            sa.Numeric(6, 5),
            nullable=False,
            server_default="0.05",
        ),
        sa.Column(
            "signals_seen",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "application_api_keys",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "application_id",
            sa.String(100),
            sa.ForeignKey("connected_applications.id"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "name",
            sa.String(120),
            nullable=False,
            server_default="Default ingestion key",
        ),
        sa.Column("key_prefix", sa.String(32), nullable=False),
        sa.Column("key_hash", sa.String(128), nullable=False, unique=True),
        sa.Column(
            "scope",
            sa.String(60),
            nullable=False,
            server_default="telemetry:ingest",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column("services", sa.Column("application_id", sa.String(100), nullable=True))
    op.create_foreign_key(
        "fk_services_application",
        "services",
        "connected_applications",
        ["application_id"],
        ["id"],
    )
    op.create_index("ix_services_application_id", "services", ["application_id"])

    op.add_column("incidents", sa.Column("application_id", sa.String(100), nullable=True))
    op.create_foreign_key(
        "fk_incidents_application",
        "incidents",
        "connected_applications",
        ["application_id"],
        ["id"],
    )
    op.create_index("ix_incidents_application_id", "incidents", ["application_id"])


def downgrade() -> None:
    op.drop_index("ix_incidents_application_id", table_name="incidents")
    op.drop_constraint("fk_incidents_application", "incidents", type_="foreignkey")
    op.drop_column("incidents", "application_id")
    op.drop_index("ix_services_application_id", table_name="services")
    op.drop_constraint("fk_services_application", "services", type_="foreignkey")
    op.drop_column("services", "application_id")
    op.drop_table("application_api_keys")
    op.drop_table("connected_applications")
