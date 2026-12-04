"""Automated Scenario A-R acceptance runner exercising real backend APIs."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
import time
from pathlib import Path
from typing import Any

import httpx

ALL_SCENARIOS = list("ABCDEFGHIJKLMNOPQR")
FLAGSHIP_SUITE = ["A", "F", "G", "H", "I", "M", "P", "Q", "R"]


def load_token(explicit: str | None) -> str:
    if explicit:
        return explicit.strip()
    token_file = Path("tmp/demo/operator-token")
    if token_file.exists():
        return token_file.read_text(encoding="utf-8").strip()
    raise SystemExit(
        "Operator token required. Run scripts/start-demo.ps1 or pass --token."
    )


def run_one(
    client: httpx.Client,
    api: str,
    scenario_id: str,
    mode: str,
    token: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    def get(path: str) -> Any:
        return client.get(api + path).raise_for_status().json()

    def post(path: str, body: dict[str, Any], method: str = "POST") -> Any:
        resp = client.request(
            method,
            api + path,
            json=body,
            headers={
                "Idempotency-Key": secrets.token_hex(16),
                "X-Operator-Token": token,
            },
        )
        if resp.is_error:
            raise RuntimeError(f"{method} {path} -> {resp.status_code}: {resp.text}")
        return resp.json()

    launched = post(
        "/scenario-lab/runs",
        {"scenario_id": scenario_id, "reasoning_mode": mode},
    )
    run_id = launched["id"]
    deadline = time.monotonic() + timeout_seconds

    reviewed_extra_o: set[str] = set()
    checkpoint_responded = False
    attribution_reviewed = False
    safety_proposed = False
    safety_approved = False
    saga_started = False
    saga_pr_approved = False
    saga_closed = False

    detail: dict[str, Any] = launched
    try:
        while time.monotonic() < deadline:
            detail = get(f"/scenario-lab/runs/{run_id}")
            if detail["status"] in {"completed", "failed"}:
                break

            # Drive genuine operator checkpoints where the scenario workflow pauses for humans
            agent = detail.get("agent")
            if (
                not checkpoint_responded
                and agent
                and (agent.get("checkpoint") or {}).get("status") == "pending"
            ):
                chk = agent["checkpoint"]
                post(
                    f"/agent/checkpoints/{chk['id']}/respond",
                    {
                        "session_id": agent["id"],
                        "version": agent["version"],
                        "action": "approve",
                        "rationale": f"Operator reviewed Scenario {scenario_id} agent checkpoint.",
                    },
                )
                checkpoint_responded = True
                time.sleep(0.5)
                continue

            inv = detail.get("investigation")
            if (
                not attribution_reviewed
                and inv
                and inv["status"]
                in {"proposed", "abstained", "more_evidence_requested"}
                and detail["scenario"]["requires_human_flow"]
            ):
                if inv.get("decision", {}).get("proposal"):
                    post(
                        f"/incidents/{inv['incident_id']}/attribution/confirm",
                        {
                            "version": inv["version"],
                            "candidate_id": None,
                            "rationale": f"Operator verified linked evidence for Scenario {scenario_id}.",
                        },
                    )
                attribution_reviewed = True
                time.sleep(0.5)
                continue

            # Scenario O: confirm all extra incidents' investigations so alert grouping links them
            if scenario_id == "O":
                for extra in detail.get("extra_incidents") or []:
                    ext_id = extra["id"]
                    if ext_id in reviewed_extra_o:
                        continue
                    ext_invs = get(f"/incidents/{ext_id}/investigations")
                    if ext_invs:
                        ext_inv = ext_invs[0]
                        if ext_inv["status"] == "proposed" and ext_inv.get(
                            "decision", {}
                        ).get("proposal"):
                            post(
                                f"/incidents/{ext_id}/attribution/confirm",
                                {
                                    "version": ext_inv["version"],
                                    "candidate_id": None,
                                    "rationale": "Operator verified alert-storm component attribution.",
                                },
                            )
                            reviewed_extra_o.add(ext_id)
                        elif ext_inv["status"] in {"confirmed", "corrected"}:
                            reviewed_extra_o.add(ext_id)

            inc = detail.get("incident")
            safety = detail.get("safety")
            controls = detail.get("controls") or {}
            if (
                detail["scenario"]["requires_human_flow"]
                and scenario_id != "O"
                and inc
                and inc["status"] == "ATTRIBUTED"
                and controls.get("effective_autonomy") in {"L0", "L1"}
                and not controls.get("stopped")
            ):
                post(
                    "/agent/autonomy",
                    {"version": controls["version"], "autonomy": "L2"},
                    method="PUT",
                )
                time.sleep(0.5)
                continue

            if (
                not safety_proposed
                and detail["scenario"]["requires_human_flow"]
                and scenario_id != "O"
                and inc
                and inc["status"] == "ATTRIBUTED"
                and not safety
            ):
                post(f"/incidents/{inc['id']}/remediation-proposals", {})
                safety_proposed = True
                time.sleep(0.5)
                continue

            if (
                not safety_approved
                and safety
                and safety["decision"]["status"] == "needs_review"
                and (safety.get("approval") or {}).get("status") == "pending"
                and controls.get("effective_autonomy") in {"L2", "L3"}
            ):
                post(
                    f"/remediation-proposals/{safety['id']}/approval",
                    {
                        "version": safety["version"],
                        "action": "approve",
                        "rationale": f"Operator approved Scenario {scenario_id} remediation proposal.",
                    },
                )
                safety_approved = True
                time.sleep(0.5)
                continue

            saga = detail.get("saga")
            if (
                not saga_started
                and safety
                and safety["decision"]["status"] == "authorized"
                and not saga
                and detail["scenario"].get("recovery_profile")
            ):
                post(
                    f"/remediation/authorizations/{safety['id']}/execute",
                    {"accelerated_replay": True},
                )
                saga_started = True
                time.sleep(0.5)
                continue

            if not saga_pr_approved and saga and saga["status"] == "waiting_for_review":
                post(
                    f"/remediation/sagas/{saga['id']}/review",
                    {
                        "version": saga["version"],
                        "action": "approve",
                        "rationale": f"Operator approved simulated PR for Scenario {scenario_id}.",
                    },
                )
                saga_pr_approved = True
                time.sleep(0.5)
                continue

            if not saga_closed and saga and saga["status"] == "verified":
                post(
                    f"/remediation/sagas/{saga['id']}/review",
                    {
                        "version": saga["version"],
                        "action": "close",
                        "rationale": f"Operator verified 300s recovery hold for Scenario {scenario_id}.",
                    },
                )
                saga_closed = True
                time.sleep(0.5)
                continue

            time.sleep(1.0)
    finally:
        # Always restore autonomy to L0 after scenario run so stack returns to safe baseline
        latest_ctrl = get("/agent/autonomy")
        if latest_ctrl.get("autonomy") != "L0":
            post(
                "/agent/autonomy",
                {"version": latest_ctrl["version"], "autonomy": "L0"},
                method="PUT",
            )

    detail = get(f"/scenario-lab/runs/{run_id}")

    return {
        "scenario_id": scenario_id,
        "run_id": run_id,
        "status": detail["status"],
        "reasoning_mode": detail["reasoning_mode"],
        "provenance": detail["provenance"],
        "incident_id": (detail.get("incident") or {}).get("id"),
        "incident_status": (detail.get("incident") or {}).get("status"),
        "safety_status": ((detail.get("safety") or {}).get("decision") or {}).get(
            "status"
        ),
        "saga_status": (detail.get("saga") or {}).get("status"),
        "verification_status": (
            (detail.get("saga") or {}).get("verification") or {}
        ).get("status"),
        "acceptance": detail["acceptance"],
        "last_error": detail.get("last_error"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", help="Run a single scenario ID (A-R)")
    parser.add_argument("--suite", choices=["flagship", "all"], default="flagship")
    parser.add_argument(
        "--mode", choices=["deterministic", "live_ai"], default="deterministic"
    )
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--token")
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument(
        "--output", type=Path, default=Path("tmp/demo/scenario-acceptance.json")
    )
    args = parser.parse_args()

    token = load_token(args.token)
    targets = (
        [args.scenario.upper()]
        if args.scenario
        else (ALL_SCENARIOS if args.suite == "all" else FLAGSHIP_SUITE)
    )
    api = args.api_url.rstrip("/") + "/api/v1"
    results: list[dict[str, Any]] = []

    with httpx.Client(timeout=15.0, trust_env=False) as client:
        for sid in targets:
            print(f"Running Scenario {sid} ({args.mode})...", flush=True)
            res = run_one(client, api, sid, args.mode, token, args.timeout)
            results.append(res)
            acc = res["acceptance"]
            print(
                f"  -> {sid}: {acc['status']} ({acc['passed_count']}/{acc['total_count']}) "
                f"[run={res['run_id']}, inc={res['incident_id']} ({res['incident_status']})]",
                flush=True,
            )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    passed = sum(1 for r in results if r["acceptance"]["status"] == "PASS")
    print(f"\nSummary: {passed}/{len(results)} scenarios passed. Report: {args.output}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
