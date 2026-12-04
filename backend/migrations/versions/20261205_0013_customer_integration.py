"""Add Phase 12 customer auth, workspaces, projects, API keys, service discovery, errors, and scoping."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261205_0013"
down_revision = "20261205_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("disabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("user_id", sa.String(100), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("csrf_token", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "workspaces",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False, unique=True),
        sa.Column(
            "owner_user_id",
            sa.String(100),
            sa.ForeignKey("users.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "workspace_members",
        sa.Column(
            "workspace_id", sa.String(100), sa.ForeignKey("workspaces.id"), primary_key=True
        ),
        sa.Column("user_id", sa.String(100), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("role", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "projects",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.String(100),
            sa.ForeignKey("workspaces.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        sa.Column("default_environment", sa.String(40), nullable=False, server_default="production"),
        sa.Column("technology", sa.String(60), nullable=False, server_default="nodejs"),
        sa.Column("slo_target", sa.Numeric(6, 5), nullable=False, server_default="0.999"),
        sa.Column("latency_threshold_ms", sa.Integer(), nullable=False, server_default="500"),
        sa.Column(
            "error_rate_alert_threshold",
            sa.Numeric(6, 5),
            nullable=False,
            server_default="0.05",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "slug", name="uq_project_ws_slug"),
    )

    op.create_table(
        "project_api_keys",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(100),
            sa.ForeignKey("projects.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("environment", sa.String(40), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("key_prefix", sa.String(32), nullable=False),
        sa.Column("key_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("scope", sa.String(60), nullable=False, server_default="telemetry:ingest"),
        sa.Column("created_by", sa.String(100), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "project_services",
        sa.Column("id", sa.String(100), sa.ForeignKey("services.id"), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(100),
            sa.ForeignKey("projects.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("environment", sa.String(40), nullable=False),
        sa.Column("service_name", sa.String(120), nullable=False),
        sa.Column("service_instance", sa.String(160), nullable=False, server_default=""),
        sa.Column("service_version", sa.String(80), nullable=False, server_default="unknown"),
        sa.Column("signals_seen", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "environment", "service_name", name="uq_proj_env_svc"),
    )

    op.create_table(
        "project_errors",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(100),
            sa.ForeignKey("projects.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("environment", sa.String(40), nullable=False),
        sa.Column(
            "service_id",
            sa.String(100),
            sa.ForeignKey("services.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("service_name", sa.String(120), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("exception_type", sa.String(160), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("route", sa.String(200), nullable=False, server_default="/"),
        sa.Column("release_version", sa.String(80), nullable=False, server_default="unknown"),
        sa.Column("stack_trace", sa.Text(), nullable=False, server_default=""),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("sample_trace_id", sa.String(64), nullable=True),
        sa.Column("incident_id", sa.String(100), sa.ForeignKey("incidents.id"), nullable=True),
        sa.UniqueConstraint("project_id", "fingerprint", name="uq_proj_error_fp"),
    )

    op.create_table(
        "project_usage_counters",
        sa.Column(
            "project_id",
            sa.String(100),
            sa.ForeignKey("projects.id"),
            primary_key=True,
        ),
        sa.Column("window_bucket", sa.String(40), primary_key=True),
        sa.Column("requests_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bytes_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "auth_rate_limits",
        sa.Column("bucket_key", sa.String(160), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.add_column("services", sa.Column("project_id", sa.String(100), nullable=True, index=True))
    op.add_column("services", sa.Column("environment", sa.String(40), nullable=True))
    op.add_column("services", sa.Column("logical_name", sa.String(120), nullable=True))
    op.create_foreign_key(
        "fk_services_project", "services", "projects", ["project_id"], ["id"]
    )
    op.create_index("ix_services_project_id", "services", ["project_id"])

    op.add_column("incidents", sa.Column("project_id", sa.String(100), nullable=True, index=True))
    op.add_column("incidents", sa.Column("environment", sa.String(40), nullable=True))
    op.create_foreign_key(
        "fk_incidents_project", "incidents", "projects", ["project_id"], ["id"]
    )
    op.create_index("ix_incidents_project_id", "incidents", ["project_id"])

    op.add_column(
        "operational_knowledge",
        sa.Column("project_id", sa.String(100), nullable=True, index=True),
    )
    op.create_foreign_key(
        "fk_knowledge_project", "operational_knowledge", "projects", ["project_id"], ["id"]
    )
    op.create_index(
        "ix_operational_knowledge_project_id", "operational_knowledge", ["project_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_operational_knowledge_project_id", table_name="operational_knowledge")
    op.drop_constraint("fk_knowledge_project", "operational_knowledge", type_="foreignkey")
    op.drop_column("operational_knowledge", "project_id")
    op.drop_index("ix_incidents_project_id", table_name="incidents")
    op.drop_constraint("fk_incidents_project", "incidents", type_="foreignkey")
    op.drop_column("incidents", "environment")
    op.drop_column("incidents", "project_id")
    op.drop_index("ix_services_project_id", table_name="services")
    op.drop_constraint("fk_services_project", "services", type_="foreignkey")
    op.drop_column("services", "logical_name")
    op.drop_column("services", "environment")
    op.drop_column("services", "project_id")
    op.drop_table("auth_rate_limits")
    op.drop_table("project_usage_counters")
    op.drop_table("project_errors")
    op.drop_table("project_services")
    op.drop_table("project_api_keys")
    op.drop_table("projects")
    op.drop_table("workspace_members")
    op.drop_table("workspaces")
    op.drop_table("user_sessions")
    op.drop_table("users")
