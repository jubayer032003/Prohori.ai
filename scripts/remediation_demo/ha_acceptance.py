"""Run Phase 8.1 acceptance against the fixed, isolated Compose project."""

import json
import re
import secrets
import subprocess
import time
from datetime import UTC, datetime, timedelta

import httpx
from environment import api_origin, phase, project, root
from verify import emit_workload, target_state


def docker(*args, **options):
    return subprocess.check_output(["docker", *args], text=True, **options).strip()


def psql(statement):
    return docker(
        "exec",
        "-i",
        f"{project}-postgres-1",
        "psql",
        "-U",
        "prohori",
        "-d",
        "prohori",
        "-XAt",
        "-v",
        "ON_ERROR_STOP=1",
        input=statement,
    )


def worker_started():
    return docker("inspect", "--format", "{{.State.StartedAt}}", f"{project}-worker-1")


def wait_for(read, predicate, timeout=55):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = read()
        except httpx.RequestError:
            time.sleep(1)
            continue
        if predicate(result):
            return result
        time.sleep(1)
    raise TimeoutError("Expected observable state did not arrive")


def revision_change(previous):
    """Model a separately observed development Git revision without editing the pool."""
    repository = root / "infra"
    subprocess.run(
        [
            "git",
            "-C",
            str(repository),
            "commit",
            "--allow-empty",
            "-m",
            "Simulated independent revision change",
        ],
        check=True,
        capture_output=True,
    )
    current = subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()
    if not all(
        re.fullmatch(r"[a-f0-9]{40}", revision) for revision in (previous, current)
    ):
        raise ValueError("Expected exact disposable Git revisions")
    result = psql(f"""
        UPDATE simulated_targets
        SET revision = '{current}', data = jsonb_set(data, '{{desired_revision}}', to_jsonb('{current}'::text))
        WHERE revision = '{previous}' AND data->>'owner_saga' IS NULL
        RETURNING revision;
    """)
    assert result.splitlines()[0] == current
    return current


def durable_counts(incident, saga):
    if not re.fullmatch(r"incident-[a-f0-9]{32}", incident) or not re.fullmatch(
        r"saga-[a-f0-9]{32}", saga
    ):
        raise ValueError("Expected exact local incident and Saga IDs")
    return json.loads(
        psql(f"""
        SELECT jsonb_build_object(
          'sagas', (SELECT count(*) FROM remediation_sagas r JOIN safety_proposals p
                    ON r.proposal_id=p.id WHERE p.incident_id='{incident}'),
          'applied_events', (SELECT count(*) FROM event_store
                    WHERE aggregate_id='{saga}' AND event_type='remediation_simulated_sync_applied'),
          'approvals', (SELECT count(*) FROM safety_proposals
                    WHERE incident_id='{incident}' AND data->'approval'->>'status'='approved'),
          'receipts', (SELECT count(*) FROM idempotency_records
                    WHERE operation='remediation.execute' AND response->>'saga_id'='{saga}'),
          'saga_events', (SELECT count(*) FROM event_store WHERE aggregate_id='{saga}'),
          'saga_outbox', (SELECT count(*) FROM transactional_outbox WHERE aggregate_id='{saga}'),
          'mutation_outbox', (SELECT count(*) FROM transactional_outbox
                    WHERE aggregate_id='{saga}' AND event_type='remediation_simulated_sync_applied'),
          'notification_intent', (SELECT count(*) FROM transactional_outbox
                    WHERE aggregate_id='{incident}' AND payload->>'notify_operator'='true'),
          'notification_receipts', (SELECT count(*) FROM transactional_outbox o
                    JOIN local_notification n ON n.id=o.id
                    WHERE o.aggregate_id='{incident}' AND o.payload->>'notify_operator'='true')
        );
    """)
    )


def main():
    assert phase == "phase81" and project == "prohori-phase81"
    operator = (root / "operator-token").read_text().strip()
    prepared = json.loads((root / "investigation.json").read_text())
    incident = prepared["incident_id"]
    incident_path = f"/incidents/{incident}"
    evidence = {"incident": incident, "trace_refs": {}}
    ports = {
        "a": "http://127.0.0.1:18201",
        "b": "http://127.0.0.1:18202",
        "ha": api_origin,
    }

    def save(**values):
        evidence.update(values)
        (root / "ha-acceptance.json").write_text(
            json.dumps(evidence, indent=2), encoding="utf-8"
        )

    def get(where, path):
        response = http.get(ports[where] + "/api/v1" + path).raise_for_status()
        if where != "ha":
            assert response.headers["X-Prohori-Instance"] == f"api-{where}"
        return response.json()

    def command(
        where,
        path,
        payload=None,
        *,
        method="POST",
        status=None,
        key=None,
        label=None,
        parent=None,
    ):
        headers = {
            "Idempotency-Key": key or secrets.token_hex(16),
            "X-Operator-Token": operator,
        }
        if parent:
            headers["traceparent"] = parent
        response = http.request(
            method, ports[where] + "/api/v1" + path, json=payload or {}, headers=headers
        )
        if status is not None:
            assert response.status_code == status, (
                path,
                response.status_code,
                response.text,
            )
        else:
            response.raise_for_status()
        replica = response.headers["X-Prohori-Instance"]
        if where != "ha":
            assert replica == f"api-{where}"
        if label:
            evidence["trace_refs"][label] = {
                "trace_id": response.headers["X-Prohori-Trace-Id"],
                "api": replica,
                "status": response.status_code,
            }
        return response.json()

    def controls(where, level):
        old = get(where, "/agent/autonomy")
        return command(
            where,
            "/agent/autonomy",
            {"version": old["version"], "autonomy": level},
            method="PUT",
        )

    def authorize(label):
        proposal = command(
            "a",
            incident_path + "/remediation-proposals",
            status=201,
            label=label + "_decide",
        )
        assert proposal["decision"]["status"] == "needs_review", proposal["decision"]
        authorized = command(
            "b",
            f"/remediation-proposals/{proposal['id']}/approval",
            {
                "version": proposal["version"],
                "action": "approve",
                "rationale": "Operator accepted the exact isolated restoration after reviewing guards",
            },
            label=label + "_approval",
        )
        assert authorized["decision"]["status"] == "authorized"
        assert all(
            guard["outcome"] == "pass" for guard in authorized["decision"]["guards"]
        )
        assert (
            authorized["decision"]["authorization"]["provenance"]
            == "postgres-simulated"
        )
        return authorized

    with httpx.Client(timeout=10, trust_env=False) as http:
        original = get("a", "/agent/autonomy")
        assert original["autonomy"] == "L0" and not original["stopped"]
        stopped_a = False
        try:
            controls("a", "L1")
            agent = command("a", incident_path + "/agent/start", label="agent_queue")
            agent_path = f"/agent/sessions/{agent['id']}"
            result = wait_for(
                lambda: get("b", agent_path),
                lambda row: row["state"] not in {"queued", "running"},
                105,
            )
            trajectory = get("b", agent_path + "/trajectory")
            assert result["using_fallback"] and any(
                row.get("provider") == "rules" for row in trajectory
            )
            assert any(row.get("reason") == "unavailable" for row in trajectory)
            assert any(row.get("authorized") is True for row in trajectory)
            save(
                agent_id=agent["id"],
                agent_status=result["state"],
                agent_steps=[
                    {
                        "trace_id": row["trace_id"],
                        "step": row.get("step"),
                        "provider": row.get("provider"),
                        "reason": row.get("reason"),
                        "tool": row.get("tool"),
                    }
                    for row in trajectory
                    if row.get("trace_id")
                ],
            )

            investigation = get("b", f"/investigations/{prepared['id']}")
            candidates = [
                c
                for c in investigation["decision"]["candidates"]
                if c["eligible"] and not c["contradictions"]
            ]
            assert len(candidates) == 1 and len(candidates[0]["evidence"]) >= 3
            reviewed = command(
                "a",
                incident_path + "/attribution/correct",
                {
                    "version": investigation["version"],
                    "candidate_id": candidates[0]["id"],
                    "rationale": "Reviewed live synthetic metric, proxy log, trace and exact Git target",
                },
                label="attribution_review",
            )
            assert reviewed["status"] == "corrected"
            controls("a", "L2")
            save(
                investigation=investigation["id"],
                investigation_trace=investigation["trace_id"],
                evaluation=investigation["context"]["evaluation"]["id"],
                evaluation_trace=investigation["context"]["evaluation"]["trace_id"],
            )

            stale = authorize("stale")
            original_target = target_state()
            new_revision = revision_change(original_target["revision"])
            stale_refusal = command(
                "b",
                f"/remediation/authorizations/{stale['id']}/execute",
                status=409,
                label="stale_rejected",
            )
            assert stale_refusal["detail"] == "authoritative_revision_changed"
            assert target_state()["applied"] == original_target["applied"]
            command("a", f"/remediation-proposals/{stale['id']}/evaluate")
            save(
                stale={
                    "proposal": stale["id"],
                    "previous_revision": original_target["revision"],
                    "current_revision": new_revision,
                    "refusal": stale_refusal["detail"],
                }
            )

            killed = authorize("emergency")
            shared = get("a", "/agent/autonomy")
            command(
                "a",
                "/agent/kill-switch/activate",
                {"version": shared["version"]},
                label="stop",
            )
            emergency_state = get("b", "/agent/autonomy")
            assert (
                emergency_state["effective_autonomy"] == "L0"
                and emergency_state["stopped"]
            )
            stopped = command(
                "b",
                f"/remediation/authorizations/{killed['id']}/execute",
                status=409,
                label="stop_rejected",
            )
            assert target_state()["revision"] == new_revision
            assert get("b", incident_path)["status"] == "ATTRIBUTED"
            command("b", f"/remediation-proposals/{killed['id']}/evaluate")
            command(
                "b",
                "/agent/kill-switch/deactivate",
                {"version": emergency_state["version"]},
            )
            save(
                emergency={
                    "proposal": killed["id"],
                    "refusal": stopped["detail"],
                    "effective_autonomy": emergency_state["effective_autonomy"],
                }
            )

            approved = authorize("execution")
            proposal = approved["id"]
            authorization = approved["decision"]["authorization"]
            assert authorization["revision"] == new_revision
            endpoint = f"/remediation/authorizations/{proposal}/execute"
            key = secrets.token_hex(16)
            caller_trace = secrets.token_hex(16)
            caller_span = secrets.token_hex(8)
            queued = command(
                "a",
                endpoint,
                status=202,
                key=key,
                label="enqueue_a",
                parent=f"00-{caller_trace}-{caller_span}-01",
            )
            saga = queued["id"]
            replay = command("b", endpoint, status=202, key=key, label="retry_b")
            assert replay["id"] == saga
            clash = command(
                "b",
                endpoint,
                {"dry_run": True},
                status=409,
                key=key,
                label="conflict_b",
            )
            assert clash["detail"] == "idempotency_key_reused"
            path = f"/remediation/sagas/{saga}"
            assert get("a", path)["status"] == "waiting_for_review"
            save(
                proposal=proposal,
                authorization=authorization,
                safety_guards=approved["decision"]["guards"],
                saga=saga,
                caller_trace=caller_trace,
                caller_span=caller_span,
                before=target_state(),
            )

            worker = worker_started()
            docker("stop", "-t", "2", f"{project}-backend-1")
            stopped_a = True
            failover = wait_for(
                lambda: http.get(api_origin + "/api/v1" + path),
                lambda r: (
                    r.status_code == 200
                    and r.headers.get("X-Prohori-Instance") == "api-b"
                ),
            )
            assert (
                failover.json()["id"] == saga
                and get("ha", incident_path)["id"] == incident
            )
            assert (
                get("ha", f"/safety/evaluations/{proposal}")["decision"][
                    "authorization"
                ]
                == authorization
            )
            assert (
                command(
                    "ha", endpoint, status=202, key=key, label="retry_during_outage"
                )["id"]
                == saga
            )
            command(
                "ha",
                path + "/review",
                {
                    "version": replay["version"],
                    "action": "approve",
                    "rationale": "Independent operator reviewed the simulated restoration diff",
                },
                label="review_during_outage",
            )
            applied = wait_for(
                lambda: get("ha", path), lambda row: row["status"] == "verifying"
            )
            assert worker_started() == worker
            after = target_state()
            assert (
                after["applied"]
                == after["desired"]
                == json.loads((root / "baseline.json").read_text())["baseline"]
            )
            assert (
                after["revision"]
                == after["desired_revision"]
                == applied["applied_revision"]
            )
            assert after["revision"] != new_revision
            counts = durable_counts(incident, saga)
            assert (
                counts["sagas"]
                == counts["applied_events"]
                == counts["receipts"]
                == counts["approvals"]
                == 1
            )
            assert counts["mutation_outbox"] == 1
            save(
                after=after,
                worker_unchanged_during_outage=True,
                during_outage=counts,
                applied_at=applied["applied_at"],
            )
            print("Applied once with API A down", saga, after["revision"], flush=True)

            docker("start", f"{project}-backend-1")
            stopped_a = False
            wait_for(
                lambda: http.get(ports["a"] + "/ready"), lambda r: r.status_code == 200
            )
            assert get("a", path) == get("b", path)
            assert (
                command(
                    "a", endpoint, status=202, key=key, label="retry_after_restore"
                )["id"]
                == saga
            )
            command(
                "b",
                path + "/review",
                {
                    "version": applied["version"],
                    "action": "close",
                    "rationale": "Demonstrate refusal before holding the recovery window",
                },
                status=409,
                label="early_closure_refused",
            )
            docker("restart", "-t", "5", f"{project}-worker-1")
            assert worker_started() != worker
            assert get("b", path)["applied_revision"] == after["revision"]
            started = datetime.fromisoformat(applied["applied_at"])
            boundary = started.replace(second=0, microsecond=0) + timedelta(minutes=2)
            for index in range(5):
                while (waiting := (boundary - datetime.now(UTC)).total_seconds()) > 0:
                    time.sleep(min(waiting, 30))
                assert emit_workload(http, boundary, index) == 0
                boundary += timedelta(minutes=1)
            verified = wait_for(
                lambda: get("a", path), lambda row: row["status"] == "verified", 85
            )
            recovery = verified["verification"]
            assert (
                recovery["cause_removed"] is True
                and recovery["symptoms_resolved"] is True
            )
            assert (
                recovery["window"]["coverage_seconds"] == 300
                and recovery["window"]["failed"] == 0
            )
            resolved = command(
                "b",
                path + "/review",
                {
                    "version": verified["version"],
                    "action": "close",
                    "rationale": "Reviewed the full measured post-mutation hold window",
                },
                label="operator_close",
            )
            final = get("a", path)
            assert final == get("b", path)
            assert (
                resolved["status"] == "completed"
                and get("ha", incident_path)["status"] == "RESOLVED"
            )
            counts = durable_counts(incident, saga)
            assert counts | {"saga_events": 6, "saga_outbox": 6} == {
                "sagas": 1,
                "applied_events": 1,
                "approvals": 1,
                "receipts": 1,
                "saga_events": 6,
                "saga_outbox": 6,
                "mutation_outbox": 1,
                "notification_intent": 1,
                "notification_receipts": 1,
            }, counts
            assert (
                counts["saga_events"] >= 6
                and counts["saga_outbox"] == counts["saga_events"]
            )
            assert target_state() == after
            save(
                final_saga=final["status"],
                final_incident="RESOLVED",
                recovery=recovery,
                events=final["events"],
                durable=counts,
            )
            print("Closed after complete measured hold", incident, counts, flush=True)
        finally:
            if stopped_a:
                docker("start", f"{project}-backend-1")
            current = get("b", "/agent/autonomy")
            if current["stopped"]:
                command(
                    "b",
                    "/agent/kill-switch/deactivate",
                    {"version": current["version"]},
                )
            controls("b", original["autonomy"])
            save()


if __name__ == "__main__":
    main()
