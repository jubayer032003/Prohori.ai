import json
import secrets
import subprocess
import time
from datetime import UTC, datetime, timedelta

import httpx
from environment import api_origin, collector, phase, project, root

run_id = secrets.token_hex(8)
route = "ledger-write"
service = "payments-api"
docker = "docker"
api = f"{api_origin}/api/v1"
evidence = {}


def save(**updates):
    evidence.update(updates)
    (root / "acceptance.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )


def target_state():
    statement = "select jsonb_build_object('revision', revision, 'desired_revision', data->'desired_revision', 'target', data->'target', 'desired', data->'desired', 'applied', data->'applied') from simulated_targets"
    command = [
        docker,
        "exec",
        f"{project}-postgres-1",
        "psql",
        "-U",
        "prohori",
        "-d",
        "prohori",
        "-Atc",
        statement,
    ]
    return json.loads(subprocess.check_output(command, text=True))


def attrs(**values):
    return [
        {"key": key, "value": {"stringValue": value}} for key, value in values.items()
    ]


def transmit(client, signal, payload):
    result = (
        client.post(f"{collector}/{signal}", json=payload).raise_for_status().json()
    )
    assert not any(result.get("partialSuccess", {}).values()), result


def emit_workload(client, boundary, index):
    config = target_state()["applied"]["spec"]["trafficPolicy"]["connectionPool"]
    connections = config["tcp"]["maxConnections"]
    pending = config["http"]["http1MaxPendingRequests"]
    simultaneous = 40
    overflow = max(0, simultaneous - connections - pending)
    stamp = time.time_ns()
    records = []
    for position in range(25):
        marker = f"p71-{run_id}:{index}:{position}"
        occurred_at = boundary - timedelta(seconds=10 + position)
        records.append(
            {
                "kind": "request",
                "event_id": marker,
                "request_id": marker,
                "schema_version": 1,
                "producer": f"{phase}-synthetic",
                "service": service,
                "route": route,
                "occurred_at": occurred_at.isoformat(),
                "attempt_number": 1,
                "final": True,
                "outcome": "error" if position < overflow else "success",
                "http_status": 503 if position < overflow else 200,
                "latency_ms": 25,
            }
        )
    records.append(
        {
            "kind": "coverage",
            "event_id": f"p71-{run_id}:{index}:coverage",
            "service": service,
            "route": route,
            "schema_version": 1,
            "producer": f"{phase}-synthetic",
            "occurred_at": boundary.isoformat(),
            "complete_seconds": 60,
        }
    )
    transmit(
        client,
        "logs",
        {
            "resourceLogs": [
                {
                    "resource": {
                        "attributes": attrs(
                            **{"service.name": "prohori-observation-source"}
                        )
                    },
                    "scopeLogs": [
                        {
                            "logRecords": [
                                {
                                    "timeUnixNano": str(stamp + offset),
                                    "body": {"stringValue": json.dumps(record)},
                                }
                                for offset, record in enumerate(records)
                            ]
                        }
                    ],
                }
            ]
        },
    )
    transmit(
        client,
        "metrics",
        {
            "resourceMetrics": [
                {
                    "resource": {"attributes": attrs(**{"service.name": service})},
                    "scopeMetrics": [
                        {
                            "metrics": [
                                {
                                    "name": "upstream_rq_pending_overflow",
                                    "gauge": {
                                        "dataPoints": [
                                            {
                                                "attributes": attrs(
                                                    route=route,
                                                    upstream_service="ledger-service",
                                                    run_id=run_id,
                                                ),
                                                "timeUnixNano": str(stamp),
                                                "asDouble": overflow,
                                            }
                                        ]
                                    },
                                }
                            ]
                        }
                    ],
                }
            ]
        },
    )
    print(
        "Closed observation minute",
        boundary.isoformat(),
        "requests",
        len(records) - 1,
        "overflow",
        overflow,
        flush=True,
    )
    return overflow


def main():
    investigation = json.loads((root / "investigation.json").read_text())
    incident = investigation["incident_id"]
    operator = (root / "operator-token").read_text().strip()
    with httpx.Client(timeout=12, trust_env=False) as client:

        def get(path):
            return client.get(api + path).raise_for_status().json()

        def command(path, body, method="POST", auth=True, key=None, status=None):
            headers = {"Idempotency-Key": key or secrets.token_hex(16)}
            if auth:
                headers["X-Operator-Token"] = operator
            response = client.request(method, api + path, json=body, headers=headers)
            if status is not None:
                assert response.status_code == status, (
                    path,
                    response.status_code,
                    response.text,
                )
            if response.is_error and status is None:
                response.raise_for_status()
            return response.json()

        def wait_saga(identity, state, timeout):
            until = time.monotonic() + timeout
            while time.monotonic() < until:
                current = get(f"/remediation/sagas/{identity}")
                if current["status"] == state:
                    return current
                assert current["status"] not in (
                    "blocked",
                    "compensated",
                    "needs_review",
                ), current
                time.sleep(2)
            raise TimeoutError(current.get("verification"))

        assert get("/remediation/status")["enabled"]
        (candidate,) = [
            c
            for c in investigation["decision"]["candidates"]
            if c["eligible"] and not c["contradictions"]
        ]
        assert (
            candidate["mechanism"] == "pending_request_overflow"
            and len(candidate["evidence"]) == 3
        )
        prior = target_state()
        assert (
            prior["revision"]
            == json.loads((root / "baseline.json").read_text())["revision"]
        )
        corrected = command(
            f"/incidents/{incident}/attribution/correct",
            {
                "version": investigation["version"],
                "candidate_id": candidate["id"],
                "rationale": "Reviewed the linked overflow metric, caller trace, proxy rejection log and exact Git pool diff.",
            },
        )
        assert corrected["status"] == "corrected"
        original_controls = get("/agent/autonomy")
        controls = command(
            "/agent/autonomy",
            {"version": original_controls["version"], "autonomy": "L2"},
            method="PUT",
        )
        assert controls["autonomy"] == "L2" and not controls["stopped"]
        save(
            incident=incident,
            investigation=investigation["id"],
            candidate=candidate,
            prior=prior,
            baseline=investigation["context"]["evaluation"]["window"],
        )
        try:
            proposal = command(f"/incidents/{incident}/remediation-proposals", {})
            save(proposal=proposal["id"], initial_decision=proposal["decision"])
            assert proposal["decision"]["status"] == "needs_review", proposal[
                "decision"
            ]
            approved = command(
                f"/remediation-proposals/{proposal['id']}/approval",
                {
                    "version": proposal["version"],
                    "action": "approve",
                    "rationale": "Authorize the exact isolated pool restoration from the recorded Git baseline.",
                },
            )
            authorization = approved["decision"]["authorization"]
            assert approved["decision"]["status"] == "authorized"
            assert (
                authorization["revision"] == prior["revision"]
                and authorization["provenance"] == "postgres-simulated"
            )
            save(authorization=authorization, authorized_decision=approved["decision"])
            endpoint = f"/remediation/authorizations/{proposal['id']}/execute"
            command(endpoint, {}, auth=False, status=403)
            command(endpoint, {"approved": True}, status=422)
            saga = command(endpoint, {})
            identity = saga["id"]
            assert command(endpoint, {})["id"] == identity
            review = f"/remediation/sagas/{identity}/review"
            command(
                review,
                {
                    "version": saga["version"],
                    "action": "approve",
                    "rationale": "Reviewed the exact simulated restoration diff against the isolated baseline.",
                },
            )
            applying = wait_saga(identity, "verifying", timeout=40)
            after = target_state()
            assert (
                after["applied"]
                == after["desired"]
                == json.loads((root / "baseline.json").read_text())["baseline"]
            )
            assert (
                after["revision"]
                == after["desired_revision"]
                == applying["applied_revision"]
                != prior["revision"]
            )
            command(
                review,
                {
                    "version": applying["version"],
                    "action": "close",
                    "rationale": "Verify that an early closure is refused.",
                },
                status=409,
            )
            save(
                saga=identity,
                after=after,
                applied_at=applying["applied_at"],
                sync=applying["sync"],
            )
            print(
                "Applied and checked persisted configuration",
                identity,
                prior["revision"],
                after["revision"],
                flush=True,
            )
            applied = datetime.fromisoformat(applying["applied_at"])
            boundary = applied.replace(second=0, microsecond=0) + timedelta(minutes=2)
            for index in range(5):
                while (waiting := (boundary - datetime.now(UTC)).total_seconds()) > 0:
                    time.sleep(min(waiting, 30))
                assert emit_workload(client, boundary, index) == 0
                boundary += timedelta(minutes=1)
            verified = wait_saga(identity, "verified", timeout=60)
            save(verified=verified["verification"], events=verified["events"])
            assert verified["verification"]["window"]["coverage_seconds"] == 300
            assert verified["verification"]["window"]["failed"] == 0
            assert (
                verified["verification"]["cause_removed"]
                and verified["verification"]["symptoms_resolved"]
            )
            closed = command(
                review,
                {
                    "version": verified["version"],
                    "action": "close",
                    "rationale": "Reviewed the complete observed recovery window and exact applied revision.",
                },
            )
            final = get(f"/incidents/{incident}")
            assert closed["status"] == "completed" and final["status"] == "RESOLVED"
            completed = get(f"/remediation/sagas/{identity}")
            save(
                final_incident=final["status"],
                final_saga=closed["status"],
                events=completed["events"],
            )
            print(
                "Completed",
                incident,
                "cause removed and symptoms recovered over 300 seconds; incident resolved by operator.",
                flush=True,
            )
        finally:
            latest = get("/agent/autonomy")
            if latest["autonomy"] != original_controls["autonomy"]:
                command(
                    "/agent/autonomy",
                    {
                        "version": latest["version"],
                        "autonomy": original_controls["autonomy"],
                    },
                    method="PUT",
                )


if __name__ == "__main__":
    main()
