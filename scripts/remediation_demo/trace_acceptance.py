"""Read the Phase 8.1 evidence back from the real Tempo deployment."""

import json
import time

import httpx
from environment import api_origin, phase, root


def main() -> None:
    if phase != "phase81":
        raise ValueError("Select the isolated phase81 demonstration")
    run = json.loads((root / "ha-acceptance.json").read_text(encoding="utf-8"))
    assert run["final_saga"] == "completed"
    references = run["trace_refs"]
    report = {}
    tempo = "http://127.0.0.1:13300"

    def found_spans(label, identity, *required):
        deadline = time.monotonic() + 18
        while time.monotonic() < deadline:
            response = http.get(f"{api_origin}/api/v1/platform/traces/{identity}")
            if response.status_code == 404:
                time.sleep(1)
                continue
            response.raise_for_status()
            document = response.json()
            spans = {span["name"]: span for span in document["spans"]}
            if required and not set(required) <= spans.keys():
                time.sleep(1)
                continue
            assert spans and not document["truncated"]
            assert document["trace_id"] == identity
            assert all(span["duration_ns"] > 0 for span in spans.values())
            assert {span["service"] for span in spans.values()} <= {
                "prohori-api",
                "prohori-worker",
            }
            report[label] = document
            return spans
        raise AssertionError(
            f"Missing exact Tempo evidence for {label} {identity}: {required}"
        )

    def event_trace(kind):
        return next(
            event["details"]["trace_id"]
            for event in reversed(run["events"])
            if event["kind"] == kind
        )

    def links(span):
        return {link["trace_id"] for link in span["links"]}

    with httpx.Client(timeout=5, trust_env=False) as http:
        evaluation_id = run["evaluation_trace"]
        evaluate = found_spans("evaluate", evaluation_id, "pipeline.observe")
        observe = evaluate["pipeline.observe"]
        assert observe["attributes"]["prohori.evaluation_id"] == run["evaluation"]
        assert observe["attributes"]["prohori.incident_id"] == run["incident"]
        assert int(observe["attributes"]["prohori.evidence_count"]) > 0
        origin = observe["links"][0]
        collect = found_spans("collect", origin["trace_id"], "pipeline.collect")
        assert collect["pipeline.collect"]["span_id"] == origin["span_id"]

        investigation_id = run["investigation_trace"]
        trace = found_spans(
            "investigation",
            investigation_id,
            "investigation.run",
            "pipeline.correlate",
            "pipeline.attribute",
        )
        investigation = trace["investigation.run"]
        assert investigation["service"] == "prohori-worker" and evaluation_id in links(
            investigation
        )
        for name in ("pipeline.correlate", "pipeline.attribute"):
            assert trace[name]["parent_span_id"] == investigation["span_id"]

        fault_id = run["agent_steps"][0]["trace_id"]
        fault = found_spans(
            "provider_fault", fault_id, "agent.step", "gen_ai.chat", "agent.fallback"
        )
        assert fault["gen_ai.chat"]["status"] == "STATUS_CODE_ERROR"
        assert fault["gen_ai.chat"]["attributes"]["prohori.reason"] == "unavailable"
        assert fault["agent.fallback"]["attributes"]["prohori.fallback"] is True
        assert {investigation_id, references["agent_queue"]["trace_id"]} <= links(
            fault["agent.step"]
        )
        for step in run["agent_steps"][1:]:
            rule = found_spans(
                f"tool_{step['step']}", step["trace_id"], "agent.tool", "gen_ai.chat"
            )
            attrs = rule["gen_ai.chat"]["attributes"]
            assert attrs["gen_ai.provider.name"] == "rules"
            assert not any(k.startswith("gen_ai.usage.") for k in attrs)
            tool = rule["agent.tool"]["attributes"]
            assert tool["prohori.tool"] == step["tool"]
            assert (
                tool["prohori.tool_authorized"] is True
                and tool["prohori.tool_execution"] == "executed"
            )

        decision = found_spans(
            "decide",
            references["execution_decide"]["trace_id"],
            "pipeline.decide",
            "safety.evaluate",
        )
        assert (
            decision["pipeline.decide"]["attributes"]["prohori.proposal_id"]
            == run["proposal"]
        )
        assert (
            int(decision["safety.evaluate"]["attributes"]["prohori.guard_count"]) == 13
        )
        stale = found_spans(
            "stale", references["stale_rejected"]["trace_id"], "safety.revalidate"
        )["safety.revalidate"]
        assert stale["status"] == "STATUS_CODE_OK" and stale["outcome"] == "refused"
        assert stale["attributes"]["prohori.reason"] == "authoritative_revision_changed"

        action = "POST /api/v1/remediation/authorizations/{identity}/execute"
        submit = found_spans(
            "submit", run["caller_trace"], action, "pipeline.remediate.plan"
        )
        assert (
            submit[action]["instance"] == "api-a"
            and submit[action]["parent_span_id"] == run["caller_span"]
        )
        retry = found_spans(
            "failover_retry", references["retry_during_outage"]["trace_id"], action
        )
        assert (
            retry[action]["instance"] == "api-b"
            and int(retry[action]["attributes"]["http.response.status_code"]) == 202
        )

        stage_id = event_trace("remediation_simulated_merge")
        found_spans(
            "stage_desired", stage_id, "pipeline.remediate", "remediate.stage_desired"
        )
        sync_id = event_trace("remediation_simulated_sync_applied")
        remediation = found_spans(
            "sync", sync_id, "pipeline.remediate", "remediate.sync", "safety.revalidate"
        )
        assert (
            remediation["remediate.sync"]["attributes"]["prohori.revision"]
            == run["after"]["revision"]
        )
        assert {
            run["caller_trace"],
            references["review_during_outage"]["trace_id"],
        } <= links(remediation["pipeline.remediate"])
        verify_id = event_trace("remediation_recovery_evaluated")
        verify = found_spans(
            "verify",
            verify_id,
            "pipeline.verify",
            "verify.hold",
            "verify.cause_removal",
            "verify.symptom_resolution",
        )
        assert sync_id in links(verify["pipeline.verify"])
        assert (
            int(verify["verify.hold"]["attributes"]["prohori.coverage_seconds"]) == 300
        )
        assert verify["verify.cause_removal"]["outcome"] == "removed"
        assert (
            verify["verify.symptom_resolution"]["attributes"][
                "prohori.symptoms_resolved"
            ]
            is True
        )
        early = found_spans(
            "early_close",
            references["early_closure_refused"]["trace_id"],
            "verify.closure_eligibility",
        )
        assert early["verify.closure_eligibility"]["outcome"] == "refused"
        close = found_spans(
            "close",
            references["operator_close"]["trace_id"],
            "verify.closure_eligibility",
        )
        assert close["verify.closure_eligibility"]["outcome"] == "eligible"

        exact = http.get(f"{tempo}/api/traces/{sync_id}").raise_for_status().json()
        assert exact.get("batches") or exact.get("resourceSpans")
        sync_time = (
            int(remediation["remediate.sync"]["start_unix_nano"]) // 1_000_000_000
        )
        search_args = {
            "q": '{ resource.service.name = "prohori-worker" && name = "remediate.sync" }',
            "limit": 20,
            "start": sync_time - 60,
            "end": sync_time + 60,
        }
        indexed = (
            http.get(f"{tempo}/api/search", params=search_args)
            .raise_for_status()
            .json()
        )
        report["tempo"] = {
            "exact_sync_id": sync_id,
            "search_sync_id_visible": any(
                row.get("traceID") == sync_id for row in indexed.get("traces", [])
            ),
            "search_matches": len(indexed.get("traces", [])),
        }

    (root / "trace-acceptance.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    for label, trace in report.items():
        if label == "tempo":
            print(label, trace)
        else:
            names = ", ".join(span["name"] for span in trace["spans"])
            print(f"{label} {trace['trace_id']} {names}")


if __name__ == "__main__":
    main()
