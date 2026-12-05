"""SQLAlchemy ORM models for minimal connected application integrations."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prohori.adapters.persistence.models import Base


class ConnectedApplicationRow(Base):
    __tablename__ = "connected_applications"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    service_name: Mapped[str] = mapped_column(String(120), nullable=False)
    canonical_service_id: Mapped[str | None] = mapped_column(
        ForeignKey("services.id"), nullable=True, unique=True
    )
    environment: Mapped[str] = mapped_column(String(40), nullable=False, default="development")
    integration_type: Mapped[str] = mapped_column(String(40), nullable=False, default="nodejs")
    slo_target: Mapped[float] = mapped_column(Numeric(6, 5), nullable=False, default=0.999)
    latency_threshold_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=500)
    error_rate_alert_threshold: Mapped[float] = mapped_column(
        Numeric(6, 5), nullable=False, default=0.05
    )
    signals_seen: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ApplicationApiKeyRow(Base):
    __tablename__ = "application_api_keys"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    application_id: Mapped[str] = mapped_column(
        ForeignKey("connected_applications.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Default ingestion key")
    key_prefix: Mapped[str] = mapped_column(String(32), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    scope: Mapped[str] = mapped_column(String(60), nullable=False, default="telemetry:ingest")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
