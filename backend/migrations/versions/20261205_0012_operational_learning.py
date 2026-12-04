"""Add operational_knowledge, learning_retrievals, and learning_evaluations tables (R14)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261205_0012"
down_revision = "20261205_0011"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "operational_knowledge",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("knowledge_key", sa.String(160), nullable=False, index=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("knowledge_kind", sa.String(40), nullable=False, index=True),
        sa.Column(
            "source_incident_id",
            sa.String(100),
            sa.ForeignKey("incidents.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("source_investigation_id", sa.String(100), nullable=False, default=""),
        sa.Column("source_correction_id", sa.String(120), nullable=False, index=True),
        sa.Column("mechanism", sa.String(100), nullable=False, index=True),
        sa.Column("resource_kind", sa.String(80), nullable=True, index=True),
        sa.Column("eligibility", sa.String(30), nullable=False, index=True),
        sa.Column("supersedes_id", sa.String(100), nullable=True),
        sa.Column("provenance", sa.String(80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.UniqueConstraint("source_correction_id", "version", name="uq_know_corr_version"),
    )

    op.create_table(
        "learning_retrievals",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column(
            "incident_id",
            sa.String(100),
            sa.ForeignKey("incidents.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("investigation_id", sa.String(100), nullable=False, index=True),
        sa.Column(
            "knowledge_id",
            sa.String(100),
            sa.ForeignKey("operational_knowledge.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("knowledge_version", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(50), nullable=False, index=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trace_id", sa.String(64), nullable=True),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )

    op.create_table(
        "learning_evaluations",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("dataset_version", sa.String(60), nullable=False),
        sa.Column("dataset_provenance", sa.String(60), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, index=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trace_id", sa.String(64), nullable=True),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("cases", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )


def downgrade():
    op.drop_table("learning_evaluations")
    op.drop_table("learning_retrievals")
    op.drop_table("operational_knowledge")
