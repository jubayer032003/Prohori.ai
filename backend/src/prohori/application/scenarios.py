"""Application orchestrator for Scenario Lab (A-R execution and live status)."""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from prohori.adapters.fixtures.loader import FixtureLoader
from prohori.adapters.persistence.models import EvidenceRow, ObservationRow, ReplaySessionRow
from prohori.adapters.persistence.remediation import RemediationSagaRow
from prohori.adapters.persistence.simulated_targets import SimulatedTargetRow
from prohori.api.platform import platform_status
from prohori.application.agent.tools import fingerprint
from prohori.domain.scenarios import SCENARIOS, ScenarioSpec, evaluate_acceptance, get_scenario


class ScenarioLabService:
    def __init__(
        self,
        *,
        database: Any,
        settings: Any,
        store: Any,
        platform_store: Any,
        replay: Any,
        reliability: Any,
        investigations: Any,
        agent: Any,
        safety: Any,
        remediation: Any,
        learning: Any,
        alert_groups_fn: Any,
        clock: Any,
    ) -> None:
        self.database = database
        self.settings = settings
        self.store = store
        self.platform_store = platform_store
        self.replay = replay
        self.reliability = reliability
        self.investigations = investigations
        self.agent = agent
        self.safety = safety
        self.remediation = remediation
        self.learning = learning
        self.alert_groups_fn = alert_groups_fn
        self.clock = clock
        self.loader = FixtureLoader(settings.fixture_root)

    def _fixture_valid(self, fixture_id: str) -> tuple[bool, str | None]:
        try:
            self.loader.load(fixture_id)
            return True, None
        except Exception as exc:
            return False, str(exc)

    def _spec_readiness(
        self, spec: ScenarioSpec, fixture_ok: bool, latest: dict[str, Any] | None
    ) -> str:
        if not fixture_ok:
            return "UNAVAILABLE"
        if latest:
            if latest["status"] in {
                "replaying",
                "investigating",
                "agent_running",
                "awaiting_human",
            }:
                return "RUNNING"
            if latest["status"] == "failed":
                return "FAILED"
            if latest["status"] == "completed":
                acc = (latest.get("acceptance") or {}).get("status")
                if acc == "PASS":
                    return "COMPLETED"
        if "simulator_enabled" in spec.prerequisites and self.remediation is None:
            return "PARTIAL"
        return "READY"

    async def catalog(self) -> list[dict[str, Any]]:
        latest_map = await self.store.latest_by_scenario()
        items: list[dict[str, Any]] = []
        for spec in SCENARIOS:
            fixture_ok, fixture_error = self._fixture_valid(spec.fixture_id)
            latest = latest_map.get(spec.id)
            readiness = self._spec_readiness(spec, fixture_ok, latest)
            items.append(
                {
                    "id": spec.id,
                    "slug": spec.slug,
                    "title": spec.title,
                    "category": spec.category,
                    "description": spec.description,
                    "expected_behavior": spec.expected_behavior,
                    "fixture_id": spec.fixture_id,
                    "fixture_valid": fixture_ok,
                    "fixture_error": fixture_error,
                    "target_service": spec.target_service,
                    "target_route": spec.target_route,
                    "required_services": list(spec.required_services),
                    "required_telemetry": list(spec.required_telemetry),
                    "required_changes": list(spec.required_changes),
                    "initial_target_spec": spec.initial_target_spec,
                    "prerequisites": list(spec.prerequisites),
                    "expected_incident": spec.expected_incident,
                    "expected_attribution": spec.expected_attribution,
                    "expected_safety": spec.expected_safety,
                    "expected_remediation": spec.expected_remediation,
                    "expected_verification": spec.expected_verification,
                    "supported_modes": list(spec.supported_modes),
                    "provenance": spec.provenance,
                    "acceptance_checks": list(spec.acceptance_checks),
                    "flagship": spec.flagship,
                    "priority_demo": spec.priority_demo,
                    "requires_agent": spec.requires_agent,
                    "requires_human_flow": spec.requires_human_flow,
                    "readiness": readiness,
                    "latest_run": latest,
                }
            )
        return items

    async def readiness(self, container: Any) -> dict[str, Any]:
        plat = await platform_status(
            self.platform_store,
            container,
            self.settings.prometheus_url,
            self.settings.platform_ha,
            self.settings.platform_slo_target,
        )
        providers = await self.agent.providers()
        catalog_items = await self.catalog()
        fixtures_valid = sum(1 for item in catalog_items if item["fixture_valid"])
        verified_count = sum(
            1
            for item in catalog_items
            if ((item.get("latest_run") or {}).get("acceptance") or {}).get("status") == "PASS"
        )
        token_configured = bool(
            self.settings.investigation_demo_token
            and len(self.settings.investigation_demo_token.get_secret_value()) >= 20
        )
        instructions: list[str] = []
        if self.remediation is None:
            instructions.append(
                "Simulator disabled — enable the development demonstration profile "
                "(scripts/start-demo.ps1)."
            )
        if not token_configured:
            instructions.append(
                "Operator token not configured — set PROHORI_INVESTIGATION_DEMO_TOKEN "
                "to enable approvals."
            )
        primary_status = providers["primary"]["status"]
        if primary_status not in {"available", "operational", "configured"}:
            instructions.append(
                "Groq unavailable or unconfigured — deterministic rules investigation "
                "remains available."
            )
        missing_fixtures = [item["id"] for item in catalog_items if not item["fixture_valid"]]
        if missing_fixtures:
            instructions.append(
                f"Scenario fixtures missing or invalid: {', '.join(missing_fixtures)}."
            )
        return {
            "environment": self.settings.environment,
            "environment_label": (
                "DEVELOPMENT SIMULATION"
                if self.remediation is not None or self.settings.demo_profile
                else "OBSERVE ONLY"
            ),
            "demo_profile": self.settings.demo_profile,
            "backend_ready": plat["database"] == "ready",
            "database": plat["database"],
            "worker": plat["worker"],
            "telemetry": plat["telemetry"],
            "load_balancer": plat["load_balancer"],
            "replicas": plat["replicas"],
            "groq": providers["primary"],
            "rules_fallback": providers.get("fallback")
            or {"provider": "rules", "status": "available"},
            "rate_limit": providers.get("rate_limit"),
            "simulator_enabled": self.remediation is not None,
            "operator_token_configured": token_configured,
            "fixtures_valid": fixtures_valid,
            "fixtures_total": len(catalog_items),
            "verified_scenarios": verified_count,
            "setup_instructions": instructions,
        }

    async def _seed_target_for_spec(self, spec: ScenarioSpec, now: datetime) -> None:
        if not spec.initial_target_spec or self.remediation is None:
            return
        cfg_spec = spec.initial_target_spec
        template_path = Path(self.settings.fixture_root) / "remediation" / "workload.json"
        import json

        workload = copy.deepcopy(json.loads(template_path.read_text(encoding="utf-8")))
        target = cfg_spec["target"]
        workload["metadata"] = {"name": target["name"], "namespace": target["namespace"]}
        pool = workload["spec"]["trafficPolicy"]["connectionPool"]
        pool["tcp"]["maxConnections"] = cfg_spec["maxConnections"]
        pool["http"]["http1MaxPendingRequests"] = cfg_spec["http1MaxPendingRequests"]
        changed_at = now - timedelta(minutes=int(cfg_spec.get("age_minutes", 180)))
        await self.remediation.simulator.initialize_scenario_target(
            target,
            workload,
            cfg_spec["revision"],
            changed_at,
            actor_type=cfg_spec.get("actor_type", "automation"),
            emergency=bool(cfg_spec.get("emergency", False)),
            change_message=cfg_spec.get("change_message", ""),
            owner=cfg_spec.get("owner", "gitops"),
            source=cfg_spec.get("source", "git"),
            drift=bool(cfg_spec.get("drift", False)),
        )

    async def launch(
        self,
        scenario_id: str,
        reasoning_mode: str,
        actor: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        spec = get_scenario(scenario_id)
        if spec is None:
            raise LookupError(f"Unknown scenario {scenario_id}")
        if reasoning_mode not in spec.supported_modes:
            if reasoning_mode == "live_ai" and "live_ai" not in spec.supported_modes:
                reasoning_mode = "deterministic"
            else:
                raise ValueError(f"Reasoning mode {reasoning_mode} unsupported for {spec.id}")
        existing = await self.store.find_by_key(idempotency_key)
        if existing:
            if existing["scenario_id"] != spec.id:
                raise ValueError("Idempotency key already used for a different scenario")
            return await self.detail(existing["id"])
        fixture_ok, err = self._fixture_valid(spec.fixture_id)
        if not fixture_ok:
            raise ValueError(f"Scenario fixture invalid: {err}")
        now = self.clock.now()
        await self._seed_target_for_spec(spec, now)
        run_id = f"run-{spec.id.lower()}-{uuid4().hex[:16]}"
        replay_row = await self.replay.create(spec.fixture_id, f"scenlab-{run_id}")
        await self.store.create(
            run_id=run_id,
            scenario_id=spec.id,
            status="replaying",
            reasoning_mode=reasoning_mode,
            replay_session_id=replay_row.id,
            now=now,
            data={
                "idempotency_key": idempotency_key,
                "actor": actor,
                "fixture_id": spec.fixture_id,
                "provenance": spec.provenance,
                "evaluation_id": None,
                "incident_id": None,
                "extra_evaluation_ids": [],
                "extra_incident_ids": [],
                "investigation_id": None,
                "extra_investigation_ids": [],
                "agent_session_id": None,
                "last_error": None,
                "clock_mode": "accelerated_development_replay"
                if spec.recovery_profile
                else "replay",
            },
        )
        return await self.detail(run_id)

    async def list_runs(self, limit: int = 30) -> list[dict[str, Any]]:
        return await self.store.list_runs(limit)

    async def detail(self, run_id: str) -> dict[str, Any]:
        run = await self.store.get(run_id)
        if run is None:
            raise LookupError("Scenario run unavailable")
        spec = get_scenario(run["scenario_id"])
        assert spec is not None
        replay_row = None
        if run.get("replay_session_id"):
            async with self.database.session() as session:
                r = await session.get(ReplaySessionRow, run["replay_session_id"])
                if r:
                    replay_row = {
                        "id": r.id,
                        "status": r.status,
                        "checkpoint": r.checkpoint,
                        "emitted_count": r.emitted_count,
                        "last_error": r.last_error,
                        "trace_id": r.payload.get("trace_id"),
                    }
        evaluation = (
            await self.reliability.store.evaluation(run["evaluation_id"])
            if run.get("evaluation_id")
            else None
        )
        incident_id = run.get("incident_id")
        incident = await self.reliability.store.incident(incident_id) if incident_id else None
        investigation = await self.investigations.history(incident_id) if incident_id else None
        extra_incidents = []
        for extra_id in run.get("extra_incident_ids") or []:
            ext_inc = await self.reliability.store.incident(extra_id)
            if ext_inc:
                extra_incidents.append(ext_inc)
        agent_session = (
            await self.agent.store.get(run["agent_session_id"])
            if run.get("agent_session_id")
            else None
        )
        trajectory = (
            await self.agent.store.trajectory(run["agent_session_id"], 100, 0)
            if run.get("agent_session_id")
            else []
        )
        safety_list = await self.safety.list(incident_id, 10, 0) if incident_id else []
        safety_eval = safety_list[0] if safety_list else None
        saga = None
        if self.remediation and safety_eval:
            async with self.database.session() as session:
                saga_row = await session.scalar(
                    select(RemediationSagaRow).where(
                        RemediationSagaRow.proposal_id == safety_eval["id"]
                    )
                )
            if saga_row:
                saga = await self.remediation.detail(saga_row.id)
        alert_groups = None
        if spec.id == "O":
            alert_groups = await self.alert_groups_fn(self.database, self.clock.now())
        controls = await self.agent.store.controls(self.agent.autonomy)
        learning_summary = await self.learning.summary_dict() if self.learning else None

        terminal = run["status"] in {"completed", "failed"}
        observed = {
            "evaluation": evaluation,
            "incident": incident,
            "extra_incidents": extra_incidents,
            "investigation": investigation,
            "agent": agent_session,
            "trajectory": trajectory,
            "safety": safety_eval,
            "saga": saga,
            "alert_groups": alert_groups,
            "terminal": terminal,
        }
        acceptance = evaluate_acceptance(spec, observed)
        stages = self._build_stages(
            spec,
            run,
            replay_row,
            evaluation,
            incident,
            investigation,
            agent_session,
            safety_eval,
            saga,
        )
        next_actions = self._next_actions(
            spec,
            run,
            incident,
            investigation,
            agent_session,
            safety_eval,
            saga,
            controls,
        )
        current_stage = next(
            (s["name"] for s in stages if s["state"] in {"Running", "Needs Review", "Blocked"}),
            stages[-1]["name"],
        )
        return {
            **run,
            "scenario": {
                "id": spec.id,
                "title": spec.title,
                "category": spec.category,
                "description": spec.description,
                "expected_behavior": spec.expected_behavior,
                "expected_incident": spec.expected_incident,
                "expected_attribution": spec.expected_attribution,
                "expected_safety": spec.expected_safety,
                "expected_remediation": spec.expected_remediation,
                "expected_verification": spec.expected_verification,
                "requires_agent": spec.requires_agent,
                "requires_human_flow": spec.requires_human_flow,
                "recovery_profile": spec.recovery_profile,
                "target_service": spec.target_service,
                "target_route": spec.target_route,
            },
            "current_stage": current_stage,
            "stages": stages,
            "next_actions": next_actions,
            "controls": controls,
            "replay": replay_row,
            "evaluation": evaluation,
            "incident": incident,
            "extra_incidents": extra_incidents,
            "investigation": investigation,
            "agent": agent_session,
            "trajectory": trajectory,
            "safety": safety_eval,
            "saga": saga,
            "alert_groups": alert_groups,
            "learning_summary": learning_summary,
            "acceptance": acceptance,
        }

    def _build_stages(
        self,
        spec: ScenarioSpec,
        run: dict[str, Any],
        replay_row: dict[str, Any] | None,
        evaluation: dict[str, Any] | None,
        incident: dict[str, Any] | None,
        investigation: dict[str, Any] | None,
        agent_session: dict[str, Any] | None,
        safety_eval: dict[str, Any] | None,
        saga: dict[str, Any] | None,
    ) -> list[dict[str, str]]:
        # 1. Collect
        if not replay_row:
            collect_state = "Pending"
        elif replay_row["status"] == "completed":
            collect_state = "Completed"
        elif replay_row["status"] == "degraded":
            collect_state = "Failed"
        else:
            collect_state = "Running"

        # 2. Observe
        if evaluation:
            observe_state = "Completed"
        elif collect_state == "Completed":
            observe_state = "Running"
        elif collect_state == "Failed":
            observe_state = "Failed"
        else:
            observe_state = "Pending"

        # 3. Correlate & 4. Attribute
        if (not incident and observe_state == "Completed") or (
            not spec.requires_agent
            and not spec.requires_human_flow
            and observe_state == "Completed"
        ):
            correlate_state = "Not Applicable"
            attribute_state = "Not Applicable"
        elif not investigation:
            correlate_state = "Pending"
            attribute_state = "Pending"
        elif investigation["status"] in {"queued", "running"}:
            correlate_state = "Running"
            attribute_state = "Running"
        elif investigation["status"] == "failed":
            correlate_state = "Failed"
            attribute_state = "Failed"
        else:
            correlate_state = "Completed"
            if investigation["status"] == "abstained" or (
                incident and incident["status"] == "NEEDS_REVIEW"
            ):
                attribute_state = "Needs Review"
            elif investigation["status"] in {"proposed", "confirmed", "corrected"}:
                if agent_session and agent_session["state"] in {"queued", "running"}:
                    attribute_state = "Running"
                elif agent_session and agent_session["state"] == "waiting_for_review":
                    attribute_state = "Needs Review"
                elif (
                    agent_session
                    and agent_session["state"] == "budget_exhausted"
                    and spec.id == "R"
                ):
                    attribute_state = "Blocked"
                elif investigation["status"] == "proposed" and spec.requires_human_flow:
                    attribute_state = "Needs Review"
                else:
                    attribute_state = "Completed"
            else:
                attribute_state = "Completed"

        # 5. Decide
        if not spec.requires_human_flow or spec.id == "O":
            decide_state = "Not Applicable"
        elif not safety_eval:
            decide_state = "Pending"
        else:
            s_status = safety_eval["decision"]["status"]
            if s_status == "authorized":
                decide_state = "Completed"
            elif s_status == "needs_review":
                decide_state = "Needs Review"
            elif s_status in {"blocked", "indeterminate", "expired"}:
                decide_state = "Blocked"
            else:
                decide_state = "Pending"

        # 6. Remediate
        if not spec.recovery_profile:
            if safety_eval and safety_eval["decision"]["status"] == "blocked":
                remediate_state = "Blocked"
            else:
                remediate_state = "Not Applicable"
        elif not saga:
            remediate_state = "Pending" if decide_state != "Blocked" else "Blocked"
        elif saga["status"] in {"waiting_for_review"}:
            remediate_state = "Needs Review"
        elif saga["status"] in {"waiting_for_ci", "waiting_for_sync"}:
            remediate_state = "Running"
        elif saga["status"] in {"blocked", "compensated", "cancelled"}:
            remediate_state = "Blocked"
        else:
            remediate_state = "Completed"

        # 7. Verify
        if not spec.recovery_profile:
            verify_state = "Not Applicable"
        elif not saga or saga["status"] in {
            "waiting_for_review",
            "waiting_for_ci",
            "waiting_for_sync",
        }:
            verify_state = "Pending"
        elif saga["status"] == "verifying":
            verify_state = "Running"
        elif saga["status"] == "needs_review":
            verify_state = "Needs Review"
        elif saga["status"] in {"verified", "completed"}:
            verify_state = "Completed"
        else:
            verify_state = "Blocked"

        # 8. Learn
        if correlate_state == "Not Applicable":
            learn_state = "Not Applicable"
        elif investigation and (
            bool(investigation.get("reviews"))
            or bool((investigation.get("learning") or {}).get("retrieved_count", 0) > 0)
            or bool(saga and saga.get("status") in {"verified", "completed", "needs_review"})
        ):
            learn_state = "Completed"
        elif attribute_state == "Needs Review":
            learn_state = "Needs Review"
        else:
            learn_state = "Pending"

        if run["status"] == "failed":
            for item in (collect_state, observe_state):
                _ = item
        return [
            {"name": "Collect", "state": collect_state},
            {"name": "Observe", "state": observe_state},
            {"name": "Correlate", "state": correlate_state},
            {"name": "Attribute", "state": attribute_state},
            {"name": "Decide", "state": decide_state},
            {"name": "Remediate", "state": remediate_state},
            {"name": "Verify", "state": verify_state},
            {"name": "Learn", "state": learn_state},
        ]

    @staticmethod
    def _next_actions(
        spec: ScenarioSpec,
        run: dict[str, Any],
        incident: dict[str, Any] | None,
        investigation: dict[str, Any] | None,
        agent_session: dict[str, Any] | None,
        safety_eval: dict[str, Any] | None,
        saga: dict[str, Any] | None,
        controls: dict[str, Any],
    ) -> list[str]:
        actions: list[str] = []
        if run["status"] in {"replaying", "investigating", "agent_running"}:
            return ["wait_for_worker"]
        if (
            agent_session
            and agent_session.get("checkpoint", {})
            and agent_session["checkpoint"].get("status") == "pending"
        ):
            actions.append("respond_agent_checkpoint")
        if (
            investigation
            and investigation["status"]
            in {
                "proposed",
                "abstained",
                "more_evidence_requested",
            }
            and (spec.requires_human_flow or investigation["status"] == "abstained")
        ):
            actions.append("review_attribution")
        if (
            spec.requires_human_flow
            and spec.id != "O"
            and incident
            and incident["status"] == "ATTRIBUTED"
            and not safety_eval
        ):
            actions.append("evaluate_safety")
        if safety_eval:
            s_status = safety_eval["decision"]["status"]
            if s_status == "needs_review":
                if controls.get("effective_autonomy") in {"L0", "L1"}:
                    actions.append("enable_l2_autonomy")
                if safety_eval.get("approval", {}).get("status") == "pending":
                    actions.append("approve_remediation_proposal")
            elif s_status == "authorized" and not saga and spec.recovery_profile:
                actions.append("start_authorized_remediation")
        if saga:
            if saga["status"] == "waiting_for_review":
                actions.append("approve_simulated_pr")
            elif saga["status"] == "verifying":
                actions.append("wait_for_verification")
            elif saga["status"] == "verified":
                actions.append("close_eligible_incident")
        return actions

    async def work_once(self) -> None:
        runs = await self.store.active_runs()
        for run in runs:
            try:
                await self._advance(run)
            except Exception as exc:
                await self.store.update(
                    run["id"],
                    status="failed",
                    now=self.clock.now(),
                    updates={"last_error": f"{type(exc).__name__}: {exc}"[:500]},
                )

    async def _advance(self, run: dict[str, Any]) -> None:
        spec = get_scenario(run["scenario_id"])
        if spec is None:
            return
        now = self.clock.now()
        status = run["status"]

        if status == "replaying":
            async with self.database.session() as session:
                replay_row = await session.get(ReplaySessionRow, run["replay_session_id"])
            if not replay_row:
                await self.store.update(
                    run["id"], status="failed", now=now, updates={"last_error": "Replay missing"}
                )
                return
            if replay_row.status == "degraded":
                await self.store.update(
                    run["id"],
                    status="failed",
                    now=now,
                    updates={"last_error": replay_row.last_error or "Replay degraded"},
                )
                return
            if replay_row.status != "completed":
                return
            primary_eval = await self.reliability.evaluate_configured(
                spec.target_service,
                route=spec.target_route,
                replay=replay_row.id,
                dry_run=False,
            )
            extra_eval_ids: list[str] = []
            extra_incident_ids: list[str] = []
            for extra_svc, extra_route in spec.extra_evaluations:
                extra_res = await self.reliability.evaluate_configured(
                    extra_svc,
                    route=extra_route,
                    replay=replay_row.id,
                    dry_run=False,
                )
                extra_eval_ids.append(extra_res["id"])
                if extra_res.get("incident_id"):
                    extra_incident_ids.append(extra_res["incident_id"])
            incident_id = primary_eval.get("incident_id")
            updates: dict[str, Any] = {
                "evaluation_id": primary_eval["id"],
                "incident_id": incident_id,
                "extra_evaluation_ids": extra_eval_ids,
                "extra_incident_ids": extra_incident_ids,
            }
            if not incident_id or (not spec.requires_agent and not spec.requires_human_flow):
                await self.store.update(run["id"], status="completed", now=now, updates=updates)
                return
            inv = await self.investigations.start(incident_id, dry_run=False)
            extra_invs = []
            for ext_inc in extra_incident_ids:
                ext_inv = await self.investigations.start(ext_inc, dry_run=False)
                extra_invs.append(ext_inv["id"])
            updates["investigation_id"] = inv["id"]
            updates["extra_investigation_ids"] = extra_invs
            await self.store.update(run["id"], status="investigating", now=now, updates=updates)
            return

        if status == "investigating":
            inv = await self.investigations.history(run["incident_id"])
            if not inv or inv["status"] in {"queued", "running"}:
                return
            for ext_inc in run.get("extra_incident_ids") or []:
                ext_inv = await self.investigations.history(ext_inc)
                if not ext_inv or ext_inv["status"] in {"queued", "running"}:
                    return
            if inv["status"] == "failed":
                await self.store.update(
                    run["id"],
                    status="failed",
                    now=now,
                    updates={"last_error": inv.get("error") or "Investigation failed"},
                )
                return
            if spec.requires_agent:
                controls = await self.agent.store.controls(self.agent.autonomy)
                if controls.get("stopped"):
                    next_state = "awaiting_human" if spec.requires_human_flow else "completed"
                    await self.store.update(
                        run["id"],
                        status=next_state,
                        now=now,
                        updates={"last_error": "Agent skipped: kill switch active"},
                    )
                    return
                if spec.id == "R":
                    agent_mode = "fault:mixed"
                elif spec.id == "Q" and run["reasoning_mode"] == "deterministic":
                    agent_mode = "fault:prompt-injection"
                else:
                    agent_mode = run["reasoning_mode"]
                session_row = await self.agent.start(
                    run["incident_id"],
                    "scenario-lab",
                    dry_run=False,
                    reasoning_mode=agent_mode,
                )
                await self.store.update(
                    run["id"],
                    status="agent_running",
                    now=now,
                    updates={"agent_session_id": session_row["id"]},
                )
                return
            next_state = "awaiting_human" if spec.requires_human_flow else "completed"
            await self.store.update(run["id"], status=next_state, now=now)
            return

        if status == "agent_running":
            session_row = await self.agent.store.get(run["agent_session_id"])
            if not session_row or session_row["state"] in {"queued", "running"}:
                return
            next_state = "awaiting_human" if spec.requires_human_flow else "completed"
            await self.store.update(run["id"], status=next_state, now=now)
            return

        if status == "awaiting_human":
            incident_id = run.get("incident_id")
            if not incident_id:
                await self.store.update(run["id"], status="completed", now=now)
                return
            incident = await self.reliability.store.incident(incident_id)
            safety_list = await self.safety.list(incident_id, 5, 0)
            safety_eval = safety_list[0] if safety_list else None
            saga = None
            if self.remediation and safety_eval:
                async with self.database.session() as session:
                    saga_row = await session.scalar(
                        select(RemediationSagaRow).where(
                            RemediationSagaRow.proposal_id == safety_eval["id"]
                        )
                    )
                if saga_row:
                    saga = await self.remediation.detail(saga_row.id)
            if (
                saga
                and saga["status"] == "verifying"
                and saga.get("verification_clock") == "accelerated_development_replay"
                and not saga.get("replay_recovery_end")
                and spec.recovery_profile
            ):
                await self._emit_replay_recovery(spec, run, saga)
            if (
                spec.id == "A"
                and incident
                and incident["status"] == "RESOLVED"
                and saga
                and saga["status"] == "completed"
            ) or (
                spec.id in {"H", "M"}
                and incident
                and incident["status"] == "ESCALATED"
                and saga
                and saga["status"] == "needs_review"
            ):
                await self.store.update(run["id"], status="completed", now=now)
            elif (
                spec.id in {"F", "G"}
                and safety_eval
                and safety_eval["decision"]["status"] in {"blocked", "needs_review"}
                and not saga
            ):
                # Terminal once the protective guard blocks execution.
                guards = {g["id"]: g["outcome"] for g in safety_eval["decision"]["guards"]}
                if (spec.id == "F" and guards.get("emergency") == "block") or (
                    spec.id == "G" and guards.get("self_heal_ownership") == "block"
                ):
                    await self.store.update(run["id"], status="completed", now=now)
            elif spec.id == "O":
                all_ids = [incident_id, *(run.get("extra_incident_ids") or [])]
                invs = [await self.investigations.history(iid) for iid in all_ids]
                if all(inv and inv["status"] in {"confirmed", "corrected"} for inv in invs):
                    await self.store.update(run["id"], status="completed", now=now)

    async def _emit_replay_recovery(
        self, spec: ScenarioSpec, run: dict[str, Any], saga: dict[str, Any]
    ) -> None:
        """Persist 300 seconds of post-sync recovery observations derived from actual DB state."""
        async with self.database.session() as session:
            target_row = await session.get(
                SimulatedTargetRow, fingerprint(saga["authorization"]["target"])
            )
        if target_row is None:
            return
        pool = target_row.data["applied"]["spec"]["trafficPolicy"]["connectionPool"]
        connections = int(pool["tcp"]["maxConnections"])
        pending = int(pool["http"]["http1MaxPendingRequests"])
        simultaneous = 40
        overflow = max(0, simultaneous - connections - pending)

        fault_end = datetime.fromisoformat(saga["fault_window_end"])
        recovery_start = fault_end
        recovery_end = recovery_start + timedelta(minutes=5)
        replay_id = run["replay_session_id"]
        service = saga["verification_scope"]["service"]
        route = saga["verification_scope"]["route"] or "edge-payment"
        provenance = run.get("provenance", "specification-derived")
        now_iso = datetime.now(UTC).isoformat()

        obs_rows: list[dict[str, Any]] = []
        ev_rows: list[dict[str, Any]] = []
        seq = 100_000

        for minute in range(1, 6):
            cov_at = recovery_start + timedelta(minutes=minute)
            seq += 1
            obs_id = f"obs-rec-{replay_id[-12:]}-{seq}"
            ev_id = f"ev-rec-{replay_id[-12:]}-{seq}"
            payload = {
                "kind": "coverage",
                "service_id": service,
                "original_timestamp": cov_at.isoformat(),
                "replay_timestamp": cov_at.isoformat(),
                "ingestion_timestamp": now_iso,
                "provenance": provenance,
                "attributes": {"route": route, "complete_seconds": 60},
            }
            obs_rows.append(
                {
                    "id": obs_id,
                    "service_id": service,
                    "observation_type": "coverage",
                    "observed_at": cov_at,
                    "window_start": cov_at,
                    "window_end": cov_at,
                    "deduplication_key": f"{replay_id}:rec:{seq}",
                    "payload": payload,
                }
            )
            ev_rows.append(
                {
                    "id": ev_id,
                    "observation_id": obs_id,
                    "evidence_type": "coverage",
                    "source": "fixture-replay",
                    "locator": f"{spec.fixture_id}#rec-{seq}",
                    "payload": payload,
                    "occurred_at": cov_at,
                }
            )

        for minute in range(5):
            for idx in range(25):
                req_at = recovery_start + timedelta(minutes=minute, seconds=10 + idx)
                profile = spec.recovery_profile
                if profile == "healthy":
                    is_fail = idx < overflow
                    attempts = (1,)
                elif profile == "failed_recovery":
                    is_fail = idx < 10
                    attempts = (1,)
                elif profile == "metastable_retry_storm":
                    is_fail = idx < 8
                    attempts = (1, 2, 3) if is_fail else (1,)
                else:
                    is_fail = idx < overflow
                    attempts = (1,)
                for attempt_num in attempts:
                    seq += 1
                    obs_id = f"obs-rec-{replay_id[-12:]}-{seq}"
                    ev_id = f"ev-rec-{replay_id[-12:]}-{seq}"
                    occurred = req_at + timedelta(milliseconds=attempt_num * 10)
                    payload = {
                        "kind": "request",
                        "service_id": service,
                        "original_timestamp": occurred.isoformat(),
                        "replay_timestamp": occurred.isoformat(),
                        "ingestion_timestamp": now_iso,
                        "provenance": provenance,
                        "attributes": {
                            "request_id": f"rec-{replay_id[-8:]}-{minute}-{idx}",
                            "route": route,
                            "outcome": "error" if is_fail else "success",
                            "http_status": 503 if is_fail else 200,
                            "attempt_number": attempt_num,
                            "final": attempt_num == attempts[-1],
                            "is_canary": False,
                            "local_rate_limited": False,
                            "latency_ms": 25 if not is_fail else 85,
                            "merchant_id": "merchant-kolapata-01",
                        },
                    }
                    obs_rows.append(
                        {
                            "id": obs_id,
                            "service_id": service,
                            "observation_type": "request",
                            "observed_at": occurred,
                            "window_start": occurred,
                            "window_end": occurred,
                            "deduplication_key": f"{replay_id}:rec:{seq}",
                            "payload": payload,
                        }
                    )
                    ev_rows.append(
                        {
                            "id": ev_id,
                            "observation_id": obs_id,
                            "evidence_type": "request",
                            "source": "fixture-replay",
                            "locator": f"{spec.fixture_id}#rec-{seq}",
                            "payload": payload,
                            "occurred_at": occurred,
                        }
                    )

        async with self.database.session() as session, session.begin():
            await session.execute(
                insert(ObservationRow)
                .values(obs_rows)
                .on_conflict_do_nothing(index_elements=[ObservationRow.deduplication_key])
            )
            await session.execute(
                insert(EvidenceRow)
                .values(ev_rows)
                .on_conflict_do_nothing(index_elements=[EvidenceRow.id])
            )

        await self.remediation.record_replay_recovery(saga["id"], recovery_start, recovery_end)
