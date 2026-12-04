"""Generate specification-derived development inputs for supported and blind-spot runs."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "fixtures"
END = datetime(2026, 1, 15, 10, 5, tzinfo=UTC)
SOURCE = ("git", "gitops", "kubernetes_audit", "feature_flag")
SERVICE = "gateway-edge"
OBJECT = {
    "kind": "DestinationRule",
    "namespace": "payments",
    "name": "ledger-service",
    "service": "ledger-service",
}


def record(kind, at, attrs, service=SERVICE, **extra):
    return {
        "kind": kind,
        "service_id": service,
        "original_timestamp": at.isoformat(),
        "attributes": attrs,
        **extra,
    }


def snapshot(connections, pending):
    return {
        "spec": {
            "trafficPolicy": {
                "connectionPool": {
                    "tcp": {"maxConnections": connections},
                    "http": {"http1MaxPendingRequests": pending},
                }
            }
        }
    }


def dataset(blind):
    event = END - timedelta(seconds=70)
    request = "attribution-request"
    route = "edge-payment"
    keys = {"request_id": request, "route": route, "upstream_service": "ledger-service"}
    trace = "341f9f01466ea02685e375cd11a2f540"
    span = "1330aa90de34bdd1"
    initial = END - timedelta(hours=3)
    prepared = [
        record(
            "coverage",
            END - timedelta(minutes=index),
            {"route": "*", "complete_seconds": 60},
        )
        for index in range(60)
    ]
    prepared.extend(
        record(
            "request",
            END - timedelta(seconds=75 + index),
            {
                "request_id": f"payment-{index}",
                "route": route,
                "outcome": "error",
                "attempt_number": 1,
                "final": True,
                "latency_ms": 35,
                "http_status": 503,
                "merchant_id": "development-merchant",
            },
        )
        for index in range(20)
    )
    prepared.extend(
        [
            record(
                "metric",
                event,
                keys,
                "payments-api",
                name="upstream_rq_pending_overflow",
                value=4,
            ),
            record(
                "metric",
                event,
                keys,
                "payments-api",
                name="upstream_cx_overflow",
                value=21,
            ),
            record(
                "log",
                event,
                keys
                | {
                    "reporter": "source",
                    "response_flags": "UO",
                    "status_code": 503,
                    "object_kind": OBJECT["kind"],
                    "object_name": OBJECT["name"],
                    "object_namespace": OBJECT["namespace"],
                    "upstream_cluster": "ledger-service",
                },
                "payments-api",
                trace_id=trace,
                span_id=span,
                severity="ERROR",
                message="Upstream request rejected by caller proxy",
            ),
            record(
                "change_git",
                initial,
                {
                    "id": "demo-pool-revision",
                    "object": OBJECT,
                    "repository": "kolapata-simulated-infrastructure",
                    "path": "mesh/payments/ledger.yaml",
                    "commit": "simulated-pool-revision",
                    "author": "mesh-author",
                    "merger": "mesh-reviewer",
                    "committed_at": (initial - timedelta(minutes=3)).isoformat(),
                    "merged_at": (initial - timedelta(minutes=2)).isoformat(),
                    "synced_at": initial.isoformat(),
                    "effective_at": initial.isoformat(),
                    "before": snapshot(200, 100),
                    "after": snapshot(20, 10),
                },
                "ledger-service",
            ),
            record(
                "change_gitops",
                event - timedelta(minutes=4),
                {
                    "id": "demo-app-rollout",
                    "object": {
                        "kind": "Deployment",
                        "namespace": "payments",
                        "name": "payments-api",
                        "service": "payments-api",
                    },
                    "repository": "kolapata-simulated-infrastructure",
                    "controller": "local-gitops",
                    "bot": "reconciler",
                    "sync_status": "applied",
                    "effective_at": (event - timedelta(minutes=4)).isoformat(),
                    "before": {"spec": {"image": "payments:81"}},
                    "after": {"spec": {"image": "payments:82"}},
                },
                "payments-api",
            ),
        ]
    )
    if not blind:
        prepared.append(
            record(
                "trace",
                event,
                keys | {"span_kind": "CLIENT", "status_code": 503},
                "payments-api",
                trace_id=trace,
                span_id=span,
                status="ERROR",
                duration_ms=12,
            )
        )
    for source in SOURCE:
        if not blind or source != "git":
            prepared.append(record(f"coverage_{source}", event, {"history_hours": 24}))
    return sorted(prepared, key=lambda item: item["original_timestamp"])


def main():
    for scenario, blind in (
        ("attribution-overflow", False),
        ("attribution-blind-spot", True),
    ):
        directory = ROOT / scenario
        directory.mkdir(exist_ok=True)
        payload = json.dumps(dataset(blind), indent=2).encode() + b"\n"
        (directory / "dataset.json").write_bytes(payload)
        manifest = {
            "id": scenario,
            "title": "Blind-spot investigation"
            if blind
            else "Competing change investigation",
            "description": "Synthetic telemetry and change inputs based on the organizer's scenario requirements.",
            "provenance": "specification-derived",
            "signals": ["metrics", "logs", "requests", "changes"]
            if blind
            else ["metrics", "logs", "traces", "requests", "changes"],
            "dataset": "dataset.json",
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        (directory / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
