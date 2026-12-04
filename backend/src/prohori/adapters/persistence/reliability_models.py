from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class ReliabilityBase(DeclarativeBase):
    pass


class EvaluationRow(ReliabilityBase):
    __tablename__ = "reliability_evaluations"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    service_id: Mapped[str] = mapped_column(String(100), index=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    result: Mapped[dict] = mapped_column(JSONB)


class EvaluationEvidenceRow(ReliabilityBase):
    __tablename__ = "reliability_evaluation_evidence"
    evaluation_id: Mapped[str] = mapped_column(
        ForeignKey("reliability_evaluations.id"), primary_key=True
    )
    evidence_id: Mapped[str] = mapped_column(String(100), primary_key=True)


class ReliabilityPolicyRow(ReliabilityBase):
    __tablename__ = "reliability_policies"
    service_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    options: Mapped[dict] = mapped_column(JSONB)
