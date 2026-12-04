"""Application orchestration, reproducible R14 evaluation, and OTel tracing for Learn."""

from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from uuid import uuid4

from prometheus_client import Counter, Histogram

from prohori.application.tracing import trace_id, trace_span
from prohori.domain.attribution.investigation import (
    Change,
    Coverage,
    FieldChange,
    ObjectIdentity,
    Signal,
    correlate,
    rank,
)
from prohori.domain.exceptions import ValidationError
from prohori.domain.learning import (
    FEEDBACK_DECISIONS,
    LEARNING_POLICY_VERSION,
    KnowledgeRetrievalMatch,
    OperationalKnowledge,
    build_operational_knowledge,
    build_recovery_knowledge,
    evaluate_attribution_quality,
    evaluate_correction_eligibility,
    evaluate_evidence_path,
    extract_incident_features,
    generate_post_incident_review,
    retrieve_operational_knowledge,
    sanitize_learning_text,
)
from prohori.domain.ports.contracts import Clock

logger = logging.getLogger(__name__)

LEARNING_RETRIEVAL_SECONDS = Histogram(
    "prohori_learning_retrieval_duration_seconds",
    "Duration of bounded operational knowledge retrieval and current-evidence revalidation",
    ("stage",),
)
LEARNING_EVALUATION_SECONDS = Histogram(
    "prohori_learning_evaluation_duration_seconds",
    "Duration of reproducible R14 attribution evaluation dataset execution",
)
LEARNING_EXECUTION_FAILURES = Counter(
    "prohori_learning_failures_total",
    "Non-fatal Learn stage execution failures isolated from monitoring and safety",
    ("operation",),
)

DATASET_VERSION = "kolapata-eval-v2"
DATASET_PROVENANCE = "specification-derived"


@dataclass(frozen=True, slots=True)
class EvaluationCaseSpec:
    case_id: str
    title: str
    category: str
    service: str
    expected_mechanism: str | None
    expected_target: str | None
    sufficient_evidence: bool
    history_complete: bool
    signals: tuple[Signal, ...]
    changes: tuple[Change, ...]
    use_prior_knowledge: bool = False


def _ts(offset_minutes: int = 0) -> datetime:
    base = datetime(2026, 12, 4, 18, 0, tzinfo=UTC)
    return base + timedelta(minutes=offset_minutes)


def _sig(
    eid: str,
    kind: str,
    service: str,
    attrs: dict[str, Any],
    *,
    offset_minutes: int = 0,
) -> Signal:
    return Signal(
        id=eid,
        kind=kind,
        source=f"eval:{kind}",
        locator=f"eval://{service}/{eid}",
        provenance="specification-derived",
        service=service,
        at=_ts(offset_minutes),
        attributes=attrs,
    )


def _build_evaluation_cases() -> tuple[EvaluationCaseSpec, ...]:
    """Reproducible specification-derived dataset covering A-R attribution and R14 learning."""
    return (
        EvaluationCaseSpec(
            case_id="eval-case-pool-overflow",
            title="Supported DestinationRule pool collapse",
            category="supported_attribution",
            service="payments-api",
            expected_mechanism="pending_request_overflow",
            expected_target="ledger-service",
            sufficient_evidence=True,
            history_complete=True,
            signals=(
                _sig(
                    "ev-c1-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "upstream_rq_pending_overflow",
                        "value": 42,
                        "upstream_service": "ledger-service",
                        "request_id": "req-c1",
                    },
                ),
                _sig(
                    "ev-c1-l",
                    "log",
                    "payments-api",
                    {
                        "status_code": 503,
                        "response_flags": "UO",
                        "reporter": "source",
                        "upstream_service": "ledger-service",
                        "request_id": "req-c1",
                        "trace_id": "tr-c1",
                        "object_kind": "DestinationRule",
                        "object_namespace": "payments",
                        "object_name": "ledger-service",
                    },
                ),
                _sig(
                    "ev-c1-t",
                    "trace",
                    "payments-api",
                    {
                        "trace_id": "tr-c1",
                        "span_id": "sp-c1",
                        "span_kind": "CLIENT",
                        "upstream_service": "ledger-service",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c1-pool",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "payments", "ledger-service", "ledger-service"
                    ),
                    effective_at=_ts(-10),
                    fields=(
                        FieldChange(
                            ("spec", "trafficPolicy", "connectionPool", "tcp", "maxConnections"),
                            200,
                            20,
                            "modified",
                        ),
                        FieldChange(
                            (
                                "spec",
                                "trafficPolicy",
                                "connectionPool",
                                "http",
                                "http1MaxPendingRequests",
                            ),
                            100,
                            10,
                            "modified",
                        ),
                    ),
                    locator="git://infra/mesh#a1",
                    provenance="specification-derived",
                ),
                Change(
                    id="chg-c1-app",
                    source="git",
                    object=ObjectIdentity("Deployment", "payments", "payments-api", "payments-api"),
                    effective_at=_ts(-6),
                    fields=(
                        FieldChange(("spec", "template", "spec", "image"), "v1", "v2", "modified"),
                    ),
                    locator="git://infra/services#a2",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-host-ejection",
            title="Outlier detection host ejection (503 UH)",
            category="supported_attribution",
            service="payments-api",
            expected_mechanism="host_ejection",
            expected_target="kyc-service",
            sufficient_evidence=True,
            history_complete=True,
            signals=(
                _sig(
                    "ev-c2-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "outlier_ejections_active",
                        "value": 3,
                        "upstream_service": "kyc-service",
                        "request_id": "req-c2",
                    },
                ),
                _sig(
                    "ev-c2-l",
                    "log",
                    "payments-api",
                    {
                        "status_code": 503,
                        "response_flags": "UH",
                        "reporter": "source",
                        "upstream_service": "kyc-service",
                        "request_id": "req-c2",
                        "trace_id": "tr-c2",
                        "object_kind": "DestinationRule",
                        "object_namespace": "risk",
                        "object_name": "kyc-service",
                    },
                ),
                _sig(
                    "ev-c2-t",
                    "trace",
                    "payments-api",
                    {
                        "trace_id": "tr-c2",
                        "span_id": "sp-c2",
                        "span_kind": "CLIENT",
                        "upstream_service": "kyc-service",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c2-uh",
                    source="gitops",
                    object=ObjectIdentity("DestinationRule", "risk", "kyc-service", "kyc-service"),
                    effective_at=_ts(-15),
                    fields=(
                        FieldChange(
                            ("spec", "trafficPolicy", "outlierDetection", "consecutive5xxErrors"),
                            10,
                            1,
                            "modified",
                        ),
                    ),
                    locator="gitops://risk/kyc",
                    provenance="specification-derived",
                ),
                Change(
                    id="chg-c2-noise",
                    source="git",
                    object=ObjectIdentity("ConfigMap", "risk", "kyc-config", "kyc-service"),
                    effective_at=_ts(-5),
                    fields=(FieldChange(("data", "logLevel"), "info", "debug", "modified"),),
                    locator="git://risk/cfg",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-feature-flag",
            title="Non-Git feature flag shedding (429 RL)",
            category="supported_attribution",
            service="gateway-edge",
            expected_mechanism="rate_limit_shedding",
            expected_target="payments-api",
            sufficient_evidence=True,
            history_complete=True,
            signals=(
                _sig(
                    "ev-c3-m",
                    "metric",
                    "gateway-edge",
                    {
                        "name": "ratelimit_over_limit",
                        "value": 19,
                        "upstream_service": "payments-api",
                        "request_id": "req-c3",
                    },
                ),
                _sig(
                    "ev-c3-l",
                    "log",
                    "gateway-edge",
                    {
                        "status_code": 429,
                        "response_flags": "RL",
                        "reporter": "source",
                        "upstream_service": "payments-api",
                        "request_id": "req-c3",
                        "trace_id": "tr-c3",
                        "object_kind": "FeatureFlag",
                        "object_namespace": "payments",
                        "object_name": "strict-edge-limiter",
                    },
                ),
                _sig(
                    "ev-c3-t",
                    "trace",
                    "gateway-edge",
                    {
                        "trace_id": "tr-c3",
                        "span_id": "sp-c3",
                        "span_kind": "CLIENT",
                        "upstream_service": "payments-api",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c3-ff",
                    source="feature_flag",
                    object=ObjectIdentity(
                        "FeatureFlag", "payments", "strict-edge-limiter", "payments-api"
                    ),
                    effective_at=_ts(-8),
                    fields=(FieldChange(("enabled",), False, True, "modified"),),
                    locator="flag://payments/strict-edge-limiter",
                    provenance="specification-derived",
                ),
                Change(
                    id="chg-c3-noise",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "payments", "payments-api", "payments-api"
                    ),
                    effective_at=_ts(-4),
                    fields=(FieldChange(("spec", "host"), "a", "b", "modified"),),
                    locator="git://payments/dr",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-deadline-timeout",
            title="VirtualService deadline reduction (504 UT)",
            category="supported_attribution",
            service="checkout-api",
            expected_mechanism="deadline_exceeded",
            expected_target="merchant-webhook",
            sufficient_evidence=True,
            history_complete=True,
            signals=(
                _sig(
                    "ev-c9-m",
                    "metric",
                    "checkout-api",
                    {
                        "name": "upstream_rq_timeout",
                        "value": 27,
                        "upstream_service": "merchant-webhook",
                        "request_id": "req-c9",
                    },
                ),
                _sig(
                    "ev-c9-l",
                    "log",
                    "checkout-api",
                    {
                        "status_code": 504,
                        "response_flags": "UT",
                        "reporter": "source",
                        "upstream_service": "merchant-webhook",
                        "request_id": "req-c9",
                        "trace_id": "tr-c9",
                        "object_kind": "VirtualService",
                        "object_namespace": "merchants",
                        "object_name": "merchant-webhook",
                    },
                ),
                _sig(
                    "ev-c9-t",
                    "trace",
                    "checkout-api",
                    {
                        "trace_id": "tr-c9",
                        "span_id": "sp-c9",
                        "span_kind": "CLIENT",
                        "upstream_service": "merchant-webhook",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c9-vs",
                    source="gitops",
                    object=ObjectIdentity(
                        "VirtualService", "merchants", "merchant-webhook", "merchant-webhook"
                    ),
                    effective_at=_ts(-14),
                    fields=(
                        FieldChange(("spec", "http", "0", "timeout"), "2s", "150ms", "modified"),
                    ),
                    locator="gitops://merchants/vs",
                    provenance="specification-derived",
                ),
                Change(
                    id="chg-c9-noise",
                    source="git",
                    object=ObjectIdentity("Deployment", "merchants", "webhook", "merchant-webhook"),
                    effective_at=_ts(-2),
                    fields=(FieldChange(("spec", "replicas"), 2, 3, "modified"),),
                    locator="git://merchants/deploy",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-k8s-audit-ratelimit",
            title="Kubernetes audit ConfigMap rate limit tightening (429 RL)",
            category="supported_attribution",
            service="payments-api",
            expected_mechanism="rate_limit_shedding",
            expected_target="merchant-webhook",
            sufficient_evidence=True,
            history_complete=True,
            signals=(
                _sig(
                    "ev-c10-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "ratelimit_over_limit",
                        "value": 64,
                        "upstream_service": "merchant-webhook",
                        "request_id": "req-c10",
                    },
                ),
                _sig(
                    "ev-c10-l",
                    "log",
                    "payments-api",
                    {
                        "status_code": 429,
                        "response_flags": "RL",
                        "reporter": "source",
                        "upstream_service": "merchant-webhook",
                        "request_id": "req-c10",
                        "trace_id": "tr-c10",
                        "object_kind": "ConfigMap",
                        "object_namespace": "merchants",
                        "object_name": "webhook-limiter",
                    },
                ),
                _sig(
                    "ev-c10-t",
                    "trace",
                    "payments-api",
                    {
                        "trace_id": "tr-c10",
                        "span_id": "sp-c10",
                        "span_kind": "CLIENT",
                        "upstream_service": "merchant-webhook",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c10-cm",
                    source="kubernetes_audit",
                    object=ObjectIdentity(
                        "ConfigMap", "merchants", "webhook-limiter", "merchant-webhook"
                    ),
                    effective_at=_ts(-20),
                    fields=(FieldChange(("data", "rateLimit"), 500, 25, "modified"),),
                    locator="audit://merchants/webhook-limiter",
                    provenance="specification-derived",
                ),
                Change(
                    id="chg-c10-noise",
                    source="git",
                    object=ObjectIdentity("Deployment", "payments", "payments-api", "payments-api"),
                    effective_at=_ts(-3),
                    fields=(FieldChange(("spec", "replicas"), 3, 4, "modified"),),
                    locator="git://payments/deploy",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-delayed-onset",
            title="Delayed onset: 3h DestinationRule outranks recent innocent deploy",
            category="supported_attribution",
            service="checkout-api",
            expected_mechanism="pending_request_overflow",
            expected_target="fx-rates-service",
            sufficient_evidence=True,
            history_complete=True,
            signals=(
                _sig(
                    "ev-c11-m",
                    "metric",
                    "checkout-api",
                    {
                        "name": "upstream_rq_pending_overflow",
                        "value": 51,
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c11",
                    },
                ),
                _sig(
                    "ev-c11-l",
                    "log",
                    "checkout-api",
                    {
                        "status_code": 503,
                        "response_flags": "UO",
                        "reporter": "source",
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c11",
                        "trace_id": "tr-c11",
                        "object_kind": "DestinationRule",
                        "object_namespace": "fx",
                        "object_name": "fx-rates-service",
                    },
                ),
                _sig(
                    "ev-c11-t",
                    "trace",
                    "checkout-api",
                    {
                        "trace_id": "tr-c11",
                        "span_id": "sp-c11",
                        "span_kind": "CLIENT",
                        "upstream_service": "fx-rates-service",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c11-innocent",
                    source="gitops",
                    object=ObjectIdentity("Deployment", "fx", "fx-rates-cache", "fx-rates-cache"),
                    effective_at=_ts(-2),
                    fields=(FieldChange(("spec", "replicas"), 2, 3, "modified"),),
                    locator="gitops://fx/cache",
                    provenance="specification-derived",
                ),
                Change(
                    id="chg-c11-old-dr",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "fx", "fx-rates-service", "fx-rates-service"
                    ),
                    effective_at=_ts(-180),
                    fields=(
                        FieldChange(
                            (
                                "spec",
                                "trafficPolicy",
                                "connectionPool",
                                "http",
                                "http1MaxPendingRequests",
                            ),
                            100,
                            10,
                            "modified",
                        ),
                    ),
                    locator="git://fx/dr-old",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-db-saturation",
            title="Upstream PostgreSQL dependency pool exhaustion (zero changes)",
            category="supported_attribution",
            service="ledger-service",
            expected_mechanism="dependency_saturation",
            expected_target="ledger-postgres-db",
            sufficient_evidence=True,
            history_complete=True,
            signals=(
                _sig(
                    "ev-c4-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "db_pool_saturation",
                        "value": 98,
                        "upstream_service": "ledger-service",
                        "request_id": "req-c4",
                    },
                ),
                _sig(
                    "ev-c4-ls",
                    "log",
                    "payments-api",
                    {
                        "status_code": 503,
                        "response_flags": "-",
                        "reporter": "source",
                        "upstream_service": "ledger-service",
                        "dependency": "ledger-postgres-db",
                        "request_id": "req-c4",
                        "trace_id": "tr-c4",
                    },
                ),
                _sig(
                    "ev-c4-ld",
                    "log",
                    "ledger-service",
                    {
                        "status_code": 503,
                        "response_flags": "-",
                        "reporter": "destination",
                        "request_id": "req-c4",
                        "trace_id": "tr-c4",
                    },
                ),
                _sig(
                    "ev-c4-tc",
                    "trace",
                    "payments-api",
                    {
                        "trace_id": "tr-c4",
                        "span_id": "sp-c4c",
                        "span_kind": "CLIENT",
                        "upstream_service": "ledger-service",
                    },
                ),
                _sig(
                    "ev-c4-ts",
                    "trace",
                    "ledger-service",
                    {
                        "trace_id": "tr-c4",
                        "span_id": "sp-c4s",
                        "span_kind": "SERVER",
                    },
                ),
                _sig(
                    "ev-c4-td",
                    "trace",
                    "ledger-service",
                    {
                        "trace_id": "tr-c4",
                        "span_id": "sp-c4d",
                        "span_kind": "CLIENT",
                        "dependency": "ledger-postgres-db",
                        "error_type": "connection_pool_exhausted",
                    },
                ),
            ),
            changes=(),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-app-failure",
            title="Verified application 500 failure with source+destination perspective",
            category="supported_attribution",
            service="settlement-service",
            expected_mechanism="application_failure",
            expected_target="settlement-service",
            sufficient_evidence=True,
            history_complete=True,
            signals=(
                _sig(
                    "ev-c12-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "application_errors",
                        "value": 33,
                        "upstream_service": "settlement-service",
                        "request_id": "req-c12",
                    },
                ),
                _sig(
                    "ev-c12-ls",
                    "log",
                    "payments-api",
                    {
                        "status_code": 500,
                        "response_flags": "-",
                        "reporter": "source",
                        "upstream_service": "settlement-service",
                        "request_id": "req-c12",
                        "trace_id": "tr-c12",
                    },
                ),
                _sig(
                    "ev-c12-ld",
                    "log",
                    "settlement-service",
                    {
                        "status_code": 500,
                        "response_flags": "-",
                        "reporter": "destination",
                        "request_id": "req-c12",
                        "trace_id": "tr-c12",
                    },
                ),
                _sig(
                    "ev-c12-tc",
                    "trace",
                    "payments-api",
                    {
                        "trace_id": "tr-c12",
                        "span_id": "sp-c12c",
                        "span_kind": "CLIENT",
                        "upstream_service": "settlement-service",
                    },
                ),
                _sig(
                    "ev-c12-ts",
                    "trace",
                    "settlement-service",
                    {
                        "trace_id": "tr-c12",
                        "span_id": "sp-c12s",
                        "span_kind": "SERVER",
                    },
                ),
            ),
            changes=(),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-baseline-competing",
            title="Baseline before correction: competing DestinationRule vs FeatureFlag",
            category="before_after_baseline",
            service="checkout-api",
            expected_mechanism="pending_request_overflow",
            expected_target="fx-rates-service",
            sufficient_evidence=True,
            history_complete=True,
            use_prior_knowledge=False,
            signals=(
                _sig(
                    "ev-c5-m1",
                    "metric",
                    "checkout-api",
                    {
                        "name": "upstream_rq_pending_overflow",
                        "value": 31,
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c5a",
                    },
                ),
                _sig(
                    "ev-c5-l1",
                    "log",
                    "checkout-api",
                    {
                        "status_code": 503,
                        "response_flags": "UO",
                        "reporter": "source",
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c5a",
                        "trace_id": "tr-c5a",
                        "object_kind": "DestinationRule",
                        "object_namespace": "fx",
                        "object_name": "fx-rates-service",
                    },
                ),
                _sig(
                    "ev-c5-t1",
                    "trace",
                    "checkout-api",
                    {
                        "trace_id": "tr-c5a",
                        "span_id": "sp-c5a",
                        "span_kind": "CLIENT",
                        "upstream_service": "fx-rates-service",
                    },
                ),
                _sig(
                    "ev-c5-m2",
                    "metric",
                    "checkout-api",
                    {
                        "name": "ratelimit_over_limit",
                        "value": 12,
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c5b",
                    },
                ),
                _sig(
                    "ev-c5-l2",
                    "log",
                    "checkout-api",
                    {
                        "status_code": 429,
                        "response_flags": "RL",
                        "reporter": "source",
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c5b",
                        "trace_id": "tr-c5b",
                        "object_kind": "FeatureFlag",
                        "object_namespace": "fx",
                        "object_name": "fx-throttle",
                    },
                ),
                _sig(
                    "ev-c5-t2",
                    "trace",
                    "checkout-api",
                    {
                        "trace_id": "tr-c5b",
                        "span_id": "sp-c5b",
                        "span_kind": "CLIENT",
                        "upstream_service": "fx-rates-service",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c5-pool",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "fx", "fx-rates-service", "fx-rates-service"
                    ),
                    effective_at=_ts(-12),
                    fields=(
                        FieldChange(
                            (
                                "spec",
                                "trafficPolicy",
                                "connectionPool",
                                "http",
                                "http1MaxPendingRequests",
                            ),
                            100,
                            12,
                            "modified",
                        ),
                    ),
                    locator="git://fx/dr",
                    provenance="specification-derived",
                ),
                Change(
                    id="chg-c5-ff",
                    source="feature_flag",
                    object=ObjectIdentity("FeatureFlag", "fx", "fx-throttle", "fx-rates-service"),
                    effective_at=_ts(-11),
                    fields=(FieldChange(("enabled",), False, True, "modified"),),
                    locator="flag://fx/fx-throttle",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-post-correction-reuse",
            title="Subsequent distinct service retrieves validated pool-overflow knowledge",
            category="before_after_learned",
            service="checkout-api",
            expected_mechanism="pending_request_overflow",
            expected_target="fx-rates-service",
            sufficient_evidence=True,
            history_complete=True,
            use_prior_knowledge=True,
            signals=(
                _sig(
                    "ev-c6-m1",
                    "metric",
                    "checkout-api",
                    {
                        "name": "upstream_rq_pending_overflow",
                        "value": 31,
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c6a",
                    },
                ),
                _sig(
                    "ev-c6-l1",
                    "log",
                    "checkout-api",
                    {
                        "status_code": 503,
                        "response_flags": "UO",
                        "reporter": "source",
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c6a",
                        "trace_id": "tr-c6a",
                        "object_kind": "DestinationRule",
                        "object_namespace": "fx",
                        "object_name": "fx-rates-service",
                    },
                ),
                _sig(
                    "ev-c6-t1",
                    "trace",
                    "checkout-api",
                    {
                        "trace_id": "tr-c6a",
                        "span_id": "sp-c6a",
                        "span_kind": "CLIENT",
                        "upstream_service": "fx-rates-service",
                    },
                ),
                _sig(
                    "ev-c6-m2",
                    "metric",
                    "checkout-api",
                    {
                        "name": "ratelimit_over_limit",
                        "value": 12,
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c6b",
                    },
                ),
                _sig(
                    "ev-c6-l2",
                    "log",
                    "checkout-api",
                    {
                        "status_code": 429,
                        "response_flags": "RL",
                        "reporter": "source",
                        "upstream_service": "fx-rates-service",
                        "request_id": "req-c6b",
                        "trace_id": "tr-c6b",
                        "object_kind": "FeatureFlag",
                        "object_namespace": "fx",
                        "object_name": "fx-throttle",
                    },
                ),
                _sig(
                    "ev-c6-t2",
                    "trace",
                    "checkout-api",
                    {
                        "trace_id": "tr-c6b",
                        "span_id": "sp-c6b",
                        "span_kind": "CLIENT",
                        "upstream_service": "fx-rates-service",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c6-pool",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "fx", "fx-rates-service", "fx-rates-service"
                    ),
                    effective_at=_ts(-12),
                    fields=(
                        FieldChange(
                            (
                                "spec",
                                "trafficPolicy",
                                "connectionPool",
                                "http",
                                "http1MaxPendingRequests",
                            ),
                            100,
                            12,
                            "modified",
                        ),
                    ),
                    locator="git://fx/dr",
                    provenance="specification-derived",
                ),
                Change(
                    id="chg-c6-ff",
                    source="feature_flag",
                    object=ObjectIdentity("FeatureFlag", "fx", "fx-throttle", "fx-rates-service"),
                    effective_at=_ts(-11),
                    fields=(FieldChange(("enabled",), False, True, "modified"),),
                    locator="flag://fx/fx-throttle",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-negative-contradiction",
            title="Negative learning: prior DestinationRule knowledge rejected on DB saturation",
            category="negative_learning",
            service="settlement-service",
            expected_mechanism="dependency_saturation",
            expected_target="settlement-postgres-db",
            sufficient_evidence=True,
            history_complete=True,
            use_prior_knowledge=True,
            signals=(
                _sig(
                    "ev-c7-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "db_pool_saturation",
                        "value": 95,
                        "upstream_service": "settlement-service",
                        "request_id": "req-c7",
                    },
                ),
                _sig(
                    "ev-c7-ls",
                    "log",
                    "payments-api",
                    {
                        "status_code": 503,
                        "response_flags": "-",
                        "reporter": "source",
                        "upstream_service": "settlement-service",
                        "dependency": "settlement-postgres-db",
                        "request_id": "req-c7",
                        "trace_id": "tr-c7",
                    },
                ),
                _sig(
                    "ev-c7-ld",
                    "log",
                    "settlement-service",
                    {
                        "status_code": 503,
                        "response_flags": "-",
                        "reporter": "destination",
                        "request_id": "req-c7",
                        "trace_id": "tr-c7",
                    },
                ),
                _sig(
                    "ev-c7-tc",
                    "trace",
                    "payments-api",
                    {
                        "trace_id": "tr-c7",
                        "span_id": "sp-c7c",
                        "span_kind": "CLIENT",
                        "upstream_service": "settlement-service",
                    },
                ),
                _sig(
                    "ev-c7-ts",
                    "trace",
                    "settlement-service",
                    {
                        "trace_id": "tr-c7",
                        "span_id": "sp-c7s",
                        "span_kind": "SERVER",
                    },
                ),
                _sig(
                    "ev-c7-td",
                    "trace",
                    "settlement-service",
                    {
                        "trace_id": "tr-c7",
                        "span_id": "sp-c7d",
                        "span_kind": "CLIENT",
                        "dependency": "settlement-postgres-db",
                        "error_type": "connection_pool_exhausted",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c7-dr",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "settlement", "settlement-service", "settlement-service"
                    ),
                    effective_at=_ts(-15),
                    fields=(
                        FieldChange(
                            (
                                "spec",
                                "trafficPolicy",
                                "connectionPool",
                                "http",
                                "http1MaxPendingRequests",
                            ),
                            100,
                            20,
                            "modified",
                        ),
                    ),
                    locator="git://settlement/dr",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-missing-evidence-abstention",
            title="Blind spot: prior knowledge with missing caller trace triggers abstention",
            category="missing_evidence",
            service="payments-api",
            expected_mechanism=None,
            expected_target=None,
            sufficient_evidence=False,
            history_complete=False,
            use_prior_knowledge=True,
            signals=(
                _sig(
                    "ev-c8-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "upstream_rq_pending_overflow",
                        "value": 24,
                        "upstream_service": "ledger-service",
                        "request_id": "req-c8",
                    },
                ),
                _sig(
                    "ev-c8-l",
                    "log",
                    "payments-api",
                    {
                        "status_code": 503,
                        "response_flags": "UO",
                        "reporter": "source",
                        "upstream_service": "ledger-service",
                        "request_id": "req-c8",
                        "trace_id": "tr-c8",
                        "object_kind": "DestinationRule",
                        "object_namespace": "payments",
                        "object_name": "ledger-service",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c8-dr",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "payments", "ledger-service", "ledger-service"
                    ),
                    effective_at=_ts(-10),
                    fields=(
                        FieldChange(
                            (
                                "spec",
                                "trafficPolicy",
                                "connectionPool",
                                "http",
                                "http1MaxPendingRequests",
                            ),
                            100,
                            10,
                            "modified",
                        ),
                    ),
                    locator="git://payments/dr",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-contradictory-upstream",
            title="Appropriate abstention: source UO contradicted by upstream SERVER span",
            category="missing_evidence",
            service="payments-api",
            expected_mechanism=None,
            expected_target=None,
            sufficient_evidence=False,
            history_complete=True,
            use_prior_knowledge=True,
            signals=(
                _sig(
                    "ev-c13-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "upstream_rq_pending_overflow",
                        "value": 15,
                        "upstream_service": "ledger-service",
                        "request_id": "req-c13",
                    },
                ),
                _sig(
                    "ev-c13-l",
                    "log",
                    "payments-api",
                    {
                        "status_code": 503,
                        "response_flags": "UO",
                        "reporter": "source",
                        "upstream_service": "ledger-service",
                        "request_id": "req-c13",
                        "trace_id": "tr-c13",
                        "object_kind": "DestinationRule",
                        "object_namespace": "payments",
                        "object_name": "ledger-service",
                    },
                ),
                _sig(
                    "ev-c13-tc",
                    "trace",
                    "payments-api",
                    {
                        "trace_id": "tr-c13",
                        "span_id": "sp-c13c",
                        "span_kind": "CLIENT",
                        "upstream_service": "ledger-service",
                    },
                ),
                _sig(
                    "ev-c13-ts",
                    "trace",
                    "ledger-service",
                    {
                        "trace_id": "tr-c13",
                        "span_id": "sp-c13s",
                        "span_kind": "SERVER",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c13-dr",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "payments", "ledger-service", "ledger-service"
                    ),
                    effective_at=_ts(-10),
                    fields=(
                        FieldChange(
                            (
                                "spec",
                                "trafficPolicy",
                                "connectionPool",
                                "http",
                                "http1MaxPendingRequests",
                            ),
                            100,
                            10,
                            "modified",
                        ),
                    ),
                    locator="git://payments/dr13",
                    provenance="specification-derived",
                ),
            ),
        ),
        EvaluationCaseSpec(
            case_id="eval-case-incomplete-history",
            title="Appropriate abstention: incomplete 4-source change history",
            category="missing_evidence",
            service="payments-api",
            expected_mechanism=None,
            expected_target=None,
            sufficient_evidence=False,
            history_complete=False,
            use_prior_knowledge=True,
            signals=(
                _sig(
                    "ev-c14-m",
                    "metric",
                    "payments-api",
                    {
                        "name": "upstream_rq_pending_overflow",
                        "value": 18,
                        "upstream_service": "ledger-service",
                        "request_id": "req-c14",
                    },
                ),
                _sig(
                    "ev-c14-l",
                    "log",
                    "payments-api",
                    {
                        "status_code": 503,
                        "response_flags": "UO",
                        "reporter": "source",
                        "upstream_service": "ledger-service",
                        "request_id": "req-c14",
                        "trace_id": "tr-c14",
                        "object_kind": "DestinationRule",
                        "object_namespace": "payments",
                        "object_name": "ledger-service",
                    },
                ),
                _sig(
                    "ev-c14-tc",
                    "trace",
                    "payments-api",
                    {
                        "trace_id": "tr-c14",
                        "span_id": "sp-c14c",
                        "span_kind": "CLIENT",
                        "upstream_service": "ledger-service",
                    },
                ),
            ),
            changes=(
                Change(
                    id="chg-c14-dr",
                    source="git",
                    object=ObjectIdentity(
                        "DestinationRule", "payments", "ledger-service", "ledger-service"
                    ),
                    effective_at=_ts(-10),
                    fields=(
                        FieldChange(
                            (
                                "spec",
                                "trafficPolicy",
                                "connectionPool",
                                "http",
                                "http1MaxPendingRequests",
                            ),
                            100,
                            10,
                            "modified",
                        ),
                    ),
                    locator="git://payments/dr14",
                    provenance="specification-derived",
                ),
            ),
        ),
    )


class LearningService:
    """Application-layer Learn coordinator bridging persistence, tracing, and R14 evaluation."""

    def __init__(self, store, database, reliability, clock: Clock) -> None:
        self.store = store
        self.database = database
        self.reliability = reliability
        self.clock = clock

    async def list_corrections(self, limit: int = 50, service: str | None = None):
        return await self.store.list_corrections(limit=limit, service=service)

    async def list_for_services(self, services: tuple[str, ...], limit: int = 25):
        return await self.store.list_for_services(services, limit=limit)

    async def list_knowledge(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        eligibility: str | None = None,
        mechanism: str | None = None,
        kind: str | None = None,
    ) -> list[OperationalKnowledge]:
        return await self.store.list_knowledge(
            limit=limit, offset=offset, eligibility=eligibility, mechanism=mechanism, kind=kind
        )

    async def get_knowledge(self, identity: str) -> dict[str, Any] | None:
        return await self.store.get_knowledge(identity)

    async def invalidate_knowledge(
        self, identity: str, actor: str, rationale: str
    ) -> dict[str, Any]:
        if len(rationale.strip()) < 8:
            raise ValidationError(
                "Invalidation requires an operator rationale of at least 8 characters"
            )
        with trace_span(
            "pipeline.learn.invalidate",
            attributes={"prohori.stage": "learn", "prohori.knowledge_id": identity},
        ) as span:
            res = await self.store.invalidate_knowledge(
                identity,
                actor=actor,
                rationale=sanitize_learning_text(rationale),
                now=self.clock.now(),
            )
            span.finish("invalidated")
            return res

    async def list_retrievals(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        incident_id: str | None = None,
        knowledge_id: str | None = None,
        outcome: str | None = None,
    ) -> list[dict[str, Any]]:
        return await self.store.list_retrievals(
            limit=limit,
            offset=offset,
            incident_id=incident_id,
            knowledge_id=knowledge_id,
            outcome=outcome,
        )

    async def list_evaluations(self, limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
        return await self.store.list_evaluations(limit=limit, offset=offset)

    async def get_evaluation(self, identity: str) -> dict[str, Any] | None:
        return await self.store.get_evaluation(identity)

    async def summary_dict(self) -> dict[str, Any]:
        return await self.store.summary_dict()

    async def metrics_snapshot(self) -> dict[str, Any]:
        base = await self.store.metrics()
        summary = await self.store.summary_dict()
        return base | {
            "reviewed_count": summary.get("reviewed_count", 0),
            "evidence_path_completeness_rate": summary.get("evidence_path_completeness_rate"),
            "attribution_precision": summary.get("attribution_precision"),
            "abstention_rate": summary.get("abstention_rate"),
            "model_retraining": False,
        }

    async def process_review(
        self,
        session: Any,
        *,
        investigation_row: Any,
        action: str,
        actor: str,
        role: str,
        selection: str | None,
        rationale: str,
        now: datetime,
    ) -> dict[str, Any] | None:
        """Record human feedback, validate knowledge eligibility, and persist knowledge."""
        decision_label = FEEDBACK_DECISIONS.get(action, action.upper())
        data = investigation_row.data or {}
        decision_block = data.get("decision") or {}
        correlation = data.get("correlation") or {}
        context = data.get("context") or {}
        candidates = decision_block.get("candidates") or []
        signals = correlation.get("signals") or []
        scoped_signal_map = {s["id"]: s for s in signals if isinstance(s, dict) and s.get("id")}

        chosen = None
        if selection:
            chosen = next((c for c in candidates if c.get("id") == selection), None)
        elif decision_block.get("proposal"):
            chosen = next(
                (c for c in candidates if c.get("id") == decision_block.get("proposal")), None
            )
        if chosen is None and candidates:
            chosen = candidates[0]

        changes = correlation.get("changes") or []
        matched_change = (
            next((ch for ch in changes if ch.get("id") == chosen.get("change_id")), None)
            if chosen and chosen.get("change_id")
            else None
        )
        target_object = matched_change.get("object") if matched_change else None
        service_name = (
            (context.get("incident") or {}).get("service")
            or (chosen.get("target") if chosen else "")
            or ""
        )
        provenance = str(
            (context.get("evaluation") or {}).get("replay")
            or ("specification-derived" if data.get("provenance") != "observed" else "observed")
        )
        mechanism = str(chosen.get("mechanism", "unknown")) if chosen else "unknown"

        with trace_span(
            "pipeline.learn",
            links=(data.get("trace_parent"),),
            attributes={
                "prohori.stage": "learn",
                "prohori.incident_id": investigation_row.incident_id,
                "prohori.investigation_id": investigation_row.id,
                "prohori.service": service_name,
                "prohori.feedback_decision": decision_label,
                "prohori.policy_version": LEARNING_POLICY_VERSION,
            },
        ) as learn_span:
            with trace_span("learn.validate_correction") as val_span:
                eligibility = evaluate_correction_eligibility(
                    decision=decision_label,
                    actor=actor,
                    role=role,
                    rationale=rationale,
                    mechanism=mechanism,
                    candidate=chosen,
                    scoped_signal_map=scoped_signal_map,
                    target_object=target_object,
                    provenance=provenance,
                )
                val_span.set(
                    **{
                        "prohori.eligibility": eligibility.status,
                        "prohori.suspicious_rationale": eligibility.suspicious_rationale,
                    }
                )
                val_span.finish(eligibility.status.lower())

            sanitized_rationale = sanitize_learning_text(rationale)
            corr_candidate = chosen or {
                "id": None,
                "mechanism": mechanism,
                "fields": [],
                "evidence": [],
            }
            rk = target_object.get("kind") if isinstance(target_object, dict) else "none"
            knowledge_key = f"{mechanism}:{rk}:{decision_label}"
            will_create_knowledge = (
                decision_label in {"CORRECTED", "CONFIRMED", "REJECTED"} and chosen is not None
            )
            corr_id = f"corr-{uuid4().hex}"
            version: int | None = None
            knowledge_id: str | None = None
            if will_create_knowledge:
                version = await self.store.next_knowledge_version(session, knowledge_key)
                knowledge_id = f"know-{sha256(f'{corr_id}:{version}'.encode()).hexdigest()[:24]}"

            correction = await self.store.record_correction(
                session,
                incident_id=investigation_row.incident_id,
                service=service_name,
                actor=actor,
                corrected_at=now,
                original_proposal=decision_block.get("proposal"),
                candidate=corr_candidate,
                target_object=target_object,
                rationale=sanitized_rationale,
                decision=decision_label,
                eligibility=eligibility.status,
                eligibility_reasons=eligibility.reasons,
                knowledge_id=knowledge_id,
                provenance=provenance,
                identity=corr_id,
                extra={
                    "investigation_id": investigation_row.id,
                    "original_version": investigation_row.version,
                    "original_mechanism": (candidates[0].get("mechanism") if candidates else None),
                    "original_score": (candidates[0].get("score") if candidates else None),
                    "policy_version": LEARNING_POLICY_VERSION,
                    "suspicious_rationale": eligibility.suspicious_rationale,
                },
            )
            await self.store.record_feedback_event(
                session,
                correction_id=correction["id"],
                decision_label=decision_label,
                eligibility_status=eligibility.status,
                reasons=eligibility.reasons,
                incident_id=investigation_row.incident_id,
                investigation_id=investigation_row.id,
                original_proposal=decision_block.get("proposal"),
                occurred_at=now,
            )

            if will_create_knowledge and version is not None and knowledge_id is not None:
                with trace_span("learn.create_knowledge") as k_span:
                    knowledge = build_operational_knowledge(
                        knowledge_id=knowledge_id,
                        knowledge_key=knowledge_key,
                        version=version,
                        knowledge_kind=eligibility.knowledge_kind,
                        incident_id=investigation_row.incident_id,
                        investigation_id=investigation_row.id,
                        correction_id=correction["id"],
                        service=service_name,
                        mechanism=mechanism,
                        candidate=corr_candidate,
                        target_object=target_object,
                        change=matched_change,
                        scoped_signal_map=scoped_signal_map,
                        dependencies=context.get("dependencies") or (),
                        rationale=sanitized_rationale,
                        eligibility=eligibility.status,
                        supersedes_id=None,
                        provenance=provenance,
                        now_iso=now.isoformat(),
                    )
                    persisted = await self.store.persist_knowledge_entry(
                        session,
                        knowledge,
                        now,
                        correlation_id=investigation_row.incident_id,
                    )
                    knowledge_id = persisted["id"] if persisted else None
                    k_span.set(**{"prohori.knowledge_id": knowledge_id, "prohori.version": version})
                    k_span.finish(eligibility.status.lower())
            learn_span.set(
                **{
                    "prohori.eligibility": eligibility.status,
                    "prohori.knowledge_id": knowledge_id or "",
                }
            )
            learn_span.finish("knowledge_created" if knowledge_id else "feedback_recorded")
            return correction | {"knowledge_id": knowledge_id}

    async def process_recovery_outcome(
        self,
        session: Any,
        *,
        saga_row: Any,
        decision: Any,
        now: datetime,
    ) -> dict[str, Any] | None:
        """Record advisory recovery outcome knowledge without granting execution authority."""
        auth = saga_row.data.get("authorization") or {}
        incident_id = auth.get("incident_id", "")
        if not incident_id:
            return None
        scope = saga_row.data.get("verification_scope") or {}
        target = saga_row.data.get("target") or {}
        mechanism = str(auth.get("mechanism") or "pending_request_overflow")
        field_paths = tuple(
            ".".join(f.get("path"))
            if isinstance(f.get("path"), (list, tuple))
            else str(f.get("path", ""))
            for f in (auth.get("fields") or [])
            if isinstance(f, dict) and f.get("path")
        )
        with trace_span(
            "learn.record_recovery_outcome",
            attributes={
                "prohori.stage": "learn",
                "prohori.incident_id": incident_id,
                "prohori.saga_id": saga_row.id,
                "prohori.cause_removed": bool(decision.cause_removed),
                "prohori.symptoms_resolved": bool(decision.symptoms_resolved),
            },
        ) as span:
            knowledge = build_recovery_knowledge(
                incident_id=incident_id,
                saga_id=saga_row.id,
                service=str(scope.get("service") or target.get("service") or ""),
                mechanism=mechanism,
                resource_kind=target.get("kind"),
                field_paths=field_paths,
                proposed_action=str(auth.get("action") or "restore_prior_fields"),
                applied_action=str(
                    saga_row.data.get("applied_action") or auth.get("action") or "restore"
                ),
                cause_removed=bool(decision.cause_removed),
                symptoms_resolved=bool(decision.symptoms_resolved),
                compensated=saga_row.status == "compensated",
                sustaining_failure=(
                    "retry_amplification"
                    if decision.cause_removed and not decision.symptoms_resolved
                    else None
                ),
                provenance=str(saga_row.data.get("provenance") or "development"),
                now_iso=now.isoformat(),
            )
            persisted = await self.store.persist_knowledge_entry(
                session,
                knowledge,
                now,
                correlation_id=incident_id,
            )
            span.finish("recorded")
            return persisted

    async def retrieve_and_revalidate(
        self,
        *,
        incident_id: str,
        investigation_id: str,
        services: tuple[str, ...],
        signals: tuple[Any, ...] | list[Any],
        changes: tuple[Any, ...] | list[Any],
        candidates: tuple[Any, ...] | list[Any],
        dependencies: tuple[Any, ...] | list[Any],
        coverage: tuple[Any, ...] | list[Any],
        limit: int = 5,
        persist_records: bool = True,
        ordering_changed: bool = False,
    ) -> dict[str, Any]:
        """Retrieve bounded eligible historical knowledge and revalidate against evidence."""
        started = time.monotonic()
        try:
            with trace_span(
                "learn.retrieve_knowledge",
                attributes={
                    "prohori.stage": "learn",
                    "prohori.incident_id": incident_id,
                    "prohori.investigation_id": investigation_id,
                },
            ) as span:
                eligible = await self.store.list_eligible_knowledge(limit=100)
                features = extract_incident_features(
                    services=services,
                    signals=signals,
                    changes=changes,
                    candidates=candidates,
                    dependencies=dependencies,
                )
                with trace_span("learn.revalidate_applicability") as rev_span:
                    matches = retrieve_operational_knowledge(
                        features=features,
                        candidates=candidates,
                        coverage=coverage,
                        knowledge_entries=eligible,
                        current_incident_id=incident_id,
                        limit=limit,
                    )
                    rev_span.set(**{"prohori.matches_count": len(matches)})
                    rev_span.finish(
                        "applicable"
                        if any(m.corroborated_by_current_candidates for m in matches)
                        else "evaluated"
                    )

                tid = trace_id()
                if persist_records and matches:
                    await self.store.record_retrievals(
                        incident_id=incident_id,
                        investigation_id=investigation_id,
                        matches=matches,
                        ordering_changed=ordering_changed,
                        trace_id_val=tid,
                        now=self.clock.now(),
                    )
                span.set(
                    **{
                        "prohori.knowledge_retrieved": len(matches),
                        "prohori.eligible_pool": len(eligible),
                    }
                )
                span.finish("retrieved" if matches else "none_matched")
                return {
                    "matches": matches,
                    "features": features,
                    "trace_id": tid,
                }
        except Exception as exc:
            LEARNING_EXECUTION_FAILURES.labels("retrieve_and_revalidate").inc()
            logger.warning("Learning retrieval isolated failure: %s", type(exc).__name__)
            return {"matches": (), "features": {}, "trace_id": None}
        finally:
            LEARNING_RETRIEVAL_SECONDS.labels("retrieve_and_revalidate").observe(
                time.monotonic() - started
            )

    async def run_evaluation(self, *, actor: str, key: str) -> dict[str, Any]:
        """Run the reproducible R14 attribution & learning evaluation dataset."""
        started = time.monotonic()
        eval_id = f"eval-{sha256(f'{actor}:{key}'.encode()).hexdigest()[:24]}"
        existing = await self.store.get_evaluation(eval_id)
        if existing is not None:
            return existing

        with trace_span(
            "learn.evaluate_dataset",
            new_trace=True,
            attributes={
                "prohori.stage": "learn",
                "prohori.dataset_version": DATASET_VERSION,
                "prohori.dataset_provenance": DATASET_PROVENANCE,
                "prohori.actor": actor,
            },
        ) as span:
            cases_spec = _build_evaluation_cases()
            # Build verified operational knowledge from a separate historical case
            # without exposing expected labels to candidate generation.
            c1 = cases_spec[0]
            c1_links = correlate(c1.signals)
            c1_dec = rank(c1.signals, c1.changes, c1_links, history_complete=True, limit=10)
            c1_sig_map = {s.id: asdict(s) for s in c1.signals}
            c1_cand = asdict(c1_dec.candidates[0])
            c1_change = asdict(c1.changes[0])
            elig = evaluate_correction_eligibility(
                decision="CORRECTED",
                actor="eval-operator",
                role="operator",
                rationale=(
                    "Verified pool overflow via linked metric, UO log, CLIENT trace, and diff."
                ),
                mechanism=c1_cand["mechanism"],
                candidate=c1_cand,
                scoped_signal_map=c1_sig_map,
                target_object=c1_change["object"],
                provenance=DATASET_PROVENANCE,
            )
            eval_knowledge = build_operational_knowledge(
                knowledge_id="know-eval-pool-overflow-v1",
                knowledge_key="pending_request_overflow:DestinationRule:CORRECTED",
                version=1,
                knowledge_kind=elig.knowledge_kind,
                incident_id="inc-eval-source-pool",
                investigation_id="inv-eval-source-pool",
                correction_id="corr-eval-source-pool",
                service=c1.service,
                mechanism=c1_cand["mechanism"],
                candidate=c1_cand,
                target_object=c1_change["object"],
                change=c1_change,
                scoped_signal_map=c1_sig_map,
                dependencies=(
                    ("gateway-edge", "payments-api", "/v1/payments/charge"),
                    ("payments-api", "ledger-service", "/v1/ledger/post"),
                ),
                rationale="Verified pool overflow on separate service",
                eligibility=elig.status,
                supersedes_id=None,
                provenance=DATASET_PROVENANCE,
                now_iso=self.clock.now().isoformat(),
            )
            knowledge_pool = (eval_knowledge,)

            evaluated_cases: list[dict[str, Any]] = []
            baseline_order: list[str] = []
            learned_order: list[str] = []

            for spec in cases_spec:
                links = correlate(spec.signals)
                cov = (
                    Coverage(
                        "git",
                        "complete" if spec.history_complete else "partial",
                        _ts(-30),
                        _ts(),
                        1,
                        "eval",
                        DATASET_PROVENANCE,
                        _ts(),
                    ),
                    Coverage(
                        "feature_flag",
                        "complete",
                        _ts(-30),
                        _ts(),
                        1,
                        "eval",
                        DATASET_PROVENANCE,
                        _ts(),
                    ),
                )
                base_dec = rank(
                    spec.signals,
                    spec.changes,
                    links,
                    history_complete=spec.history_complete,
                    limit=10,
                )
                matches: tuple[KnowledgeRetrievalMatch, ...] = ()
                final_dec = base_dec
                if spec.use_prior_knowledge:
                    feats = extract_incident_features(
                        services=(spec.service,),
                        signals=spec.signals,
                        changes=spec.changes,
                        candidates=base_dec.candidates,
                        dependencies=(("checkout-api", "fx-rates-service", "/fx"),),
                    )
                    matches = retrieve_operational_knowledge(
                        features=feats,
                        candidates=base_dec.candidates,
                        coverage=cov,
                        knowledge_entries=knowledge_pool,
                        current_incident_id=f"inc-{spec.case_id}",
                        limit=5,
                    )
                    final_dec = rank(
                        spec.signals,
                        spec.changes,
                        links,
                        history_complete=spec.history_complete,
                        limit=10,
                        knowledge_matches=matches,
                    )

                if spec.case_id == "eval-case-baseline-competing":
                    baseline_order = [c.mechanism for c in base_dec.candidates]
                if spec.case_id == "eval-case-post-correction-reuse":
                    learned_order = [c.mechanism for c in final_dec.candidates]

                inv_shape = {
                    "correlation": {
                        "signals": [asdict(s) for s in spec.signals],
                        "changes": [asdict(ch) for ch in spec.changes],
                        "links": [asdict(lk) for lk in links],
                        "coverage": [asdict(c) for c in cov],
                    },
                    "decision": asdict(final_dec),
                }
                ev_path = evaluate_evidence_path(inv_shape)
                eligible_cands = [c for c in final_dec.candidates if c.eligible]
                if final_dec.proposal:
                    chosen_cand = next(
                        c for c in final_dec.candidates if c.id == final_dec.proposal
                    )
                    predicted_mech = chosen_cand.mechanism
                    predicted_target = chosen_cand.target
                    abstained = False
                    supported = chosen_cand.eligible and ev_path["status"] == "complete"
                elif (
                    spec.use_prior_knowledge
                    and matches
                    and any(m.applicability == "applicable_advisory" for m in matches)
                    and eligible_cands
                ):
                    # With equal current-evidence scores, retrieved knowledge breaks the tie.
                    top_cand = eligible_cands[0]
                    predicted_mech = top_cand.mechanism
                    predicted_target = top_cand.target
                    abstained = False
                    supported = top_cand.eligible and ev_path["status"] == "complete"
                else:
                    predicted_mech = None
                    predicted_target = None
                    abstained = True
                    supported = True

                evaluated_cases.append(
                    {
                        "case_id": spec.case_id,
                        "title": spec.title,
                        "category": spec.category,
                        "service": spec.service,
                        "expected_mechanism": spec.expected_mechanism,
                        "expected_target": spec.expected_target,
                        "sufficient_evidence": spec.sufficient_evidence,
                        "has_ground_truth": True,
                        "reviewed": True,
                        "predicted_mechanism": predicted_mech,
                        "predicted_target": predicted_target,
                        "abstained": abstained,
                        "supported": supported,
                        "top_score": final_dec.candidates[0].score if final_dec.candidates else 0,
                        "evidence_path_status": ev_path["status"],
                        "missing_evidence_components": ev_path["missing_components"],
                        "knowledge_retrieved_count": len(matches),
                        "knowledge_outcomes": [
                            {"id": m.knowledge_id, "applicability": m.applicability}
                            for m in matches
                        ],
                    }
                )

            quality = evaluate_attribution_quality(evaluated_cases)
            base_case = next(
                c for c in evaluated_cases if c["case_id"] == "eval-case-baseline-competing"
            )
            post_case = next(
                c for c in evaluated_cases if c["case_id"] == "eval-case-post-correction-reuse"
            )
            quality["before_after_comparison"] = {
                "baseline_case_id": base_case["case_id"],
                "baseline_outcome": "abstained_tie"
                if base_case["abstained"]
                else base_case["predicted_mechanism"],
                "baseline_order": baseline_order,
                "post_correction_case_id": post_case["case_id"],
                "post_correction_outcome": post_case["predicted_mechanism"],
                "post_correction_order": learned_order,
                "knowledge_retrieved": post_case["knowledge_retrieved_count"] > 0,
                "ordering_changed": baseline_order != learned_order
                or (base_case["abstained"] and not post_case["abstained"]),
                "correct_after_learning": post_case["predicted_mechanism"]
                == post_case["expected_mechanism"],
            }
            quality["dataset_provenance"] = DATASET_PROVENANCE
            quality["note"] = (
                "Reproducible specification-derived dataset evaluation; ground-truth labels "
                "withheld from inference and candidate generation. No model retraining performed."
            )

            now = self.clock.now()
            saved = await self.store.save_evaluation(
                eval_id=eval_id,
                dataset_version=DATASET_VERSION,
                dataset_provenance=DATASET_PROVENANCE,
                now=now,
                trace_id_val=trace_id(),
                summary_data=quality,
                cases=evaluated_cases,
            )
            span.set(
                **{
                    "prohori.precision": quality.get("attribution_precision") or 0.0,
                    "prohori.ground_truth_cases": quality["ground_truth_cases"],
                }
            )
            span.finish("completed")
        LEARNING_EVALUATION_SECONDS.observe(time.monotonic() - started)
        return saved

    async def post_incident_review(self, incident_id: str) -> dict[str, Any] | None:
        """Assemble structured R14 post-incident review from persisted PostgreSQL records."""
        incident = await self.reliability.incident(incident_id)
        if incident is None:
            return None
        evaluation = (
            await self.reliability.evaluation(incident["evaluation_id"])
            if incident.get("evaluation_id")
            else None
        )
        artifacts = await self.store.incident_artifacts(incident_id)
        retrievals = await self.list_retrievals(incident_id=incident_id, limit=20)
        return generate_post_incident_review(
            incident=incident,
            evaluation=evaluation,
            investigation=artifacts["investigation"],
            safety=artifacts["safety"],
            saga=artifacts["saga"],
            retrievals=retrievals,
            created_knowledge=artifacts["created_knowledge"],
            generated_at=self.clock.now().isoformat(),
        )
