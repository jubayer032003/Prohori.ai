import asyncio
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from typing import Protocol

from prohori.application.pipeline.contracts import StageResult
from prohori.application.reliability import ReliabilityStore, serial
from prohori.application.reliability_observe import ObserveReliability
from prohori.application.tracing import trace_id, trace_parent, trace_span
from prohori.domain.attribution.investigation import (
    MECHANISM_POLICY_VERSION,
    Change,
    ChangeScope,
    Coverage,
    GraphRelationship,
    Link,
    Signal,
    correlate,
    rank,
)
from prohori.domain.exceptions import ValidationError
from prohori.domain.learning import match_prior_corrections
from prohori.domain.ports.contracts import ChangeEvent, Clock, IncidentCommand

CHANGE_SOURCES = ("git", "gitops", "kubernetes_audit", "feature_flag")


@dataclass(frozen=True, slots=True)
class InvestigationBudget:
    services: int
    records: int
    history_hours: int
    signal_minutes: int
    seconds: int
    candidates: int


@dataclass(frozen=True, slots=True)
class InvestigationContext:
    incident: dict
    evaluation: dict
    observe: StageResult
    dependencies: tuple[tuple[str, str, str], ...]
    services: tuple[str, ...]
    start: datetime
    end: datetime
    change_start: datetime
    budget: InvestigationBudget


@dataclass(frozen=True, slots=True)
class CorrelatedEvidence:
    signals: tuple[Signal, ...]
    changes: tuple[Change, ...]
    links: tuple[Link, ...]
    coverage: tuple[Coverage, ...]
    gaps: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Review:
    version: int
    action: str
    candidate_id: str | None
    actor: str
    role: str
    rationale: str
    key: str
    dry_run: bool


class InvestigationEvidence(ChangeEvent, Protocol):
    async def signals(
        self, context: InvestigationContext, signal: str
    ) -> tuple[tuple[Signal, ...], Coverage]: ...


class InvestigationStore(Protocol):
    async def topology(self) -> tuple[tuple[str, str, str], ...]: ...
    async def get(self, identity: str) -> dict | None: ...
    async def for_incident(self, identity: str) -> dict | None: ...
    async def queue(self, incident: str, context: dict, now: datetime) -> dict: ...
    async def claim(self, now: datetime, seconds: int) -> tuple[str, str, str, str] | None: ...
    async def finish(self, identity: str, lease: str, result: dict, now: datetime) -> None: ...
    async def review(self, incident: str, review: Review, now: datetime) -> dict: ...
    async def eligible(self) -> str | None: ...
    async def timeline(self, identity: str) -> list[dict]: ...


class CorrelateInvestigation:
    def __init__(self, evidence: InvestigationEvidence, clock: Clock) -> None:
        self.evidence = evidence
        self.clock = clock

    async def execute(self, context: InvestigationContext) -> CorrelatedEvidence:
        signals = ("metric", "log", "trace")
        change_scope = ChangeScope(
            context.evaluation["replay"],
            context.services,
            context.change_start,
            context.end,
            context.budget.history_hours,
            context.budget.records,
        )

        async def retrieve(source: str):
            from_signal = source in signals
            try:
                async with asyncio.timeout(context.budget.seconds):
                    if from_signal:
                        return await self.evidence.signals(context, source)
                    return await self.evidence.list_changes(change_scope, source)
            except TimeoutError:
                start = context.start if from_signal else context.change_start
                return (), Coverage(
                    source,
                    "unavailable",
                    start,
                    context.end,
                    0,
                    source,
                    "unknown",
                    self.clock.now(),
                    "Query budget exhausted",
                )

        results = await asyncio.gather(
            *(retrieve(source) for source in (*signals, *CHANGE_SOURCES))
        )
        coverage = tuple(item[1] for item in results)
        found = tuple(
            sorted(
                {item.id: item for rows, _ in results[:3] for item in rows}.values(),
                key=lambda item: item.id,
            )
        )
        changes = tuple(item for rows, _ in results[3:] for item in rows)
        links = correlate(found)
        connected = {endpoint for link in links for endpoint in (link.left, link.right)}
        gaps = [f"{item.source}: {item.reason}" for item in coverage if item.reason]
        gaps.extend(
            f"No exact cross-signal join for {item.id}"
            for item in found
            if item.id not in connected
        )
        span_keys = {
            (item.attributes.get("trace_id"), item.attributes.get("span_id"))
            for item in found
            if item.kind == "trace"
        }
        gaps.extend(
            f"Parent span unavailable for {item.id}"
            for item in found
            if item.kind == "trace"
            and item.attributes.get("parent_span_id")
            and (item.attributes.get("trace_id"), item.attributes["parent_span_id"])
            not in span_keys
        )
        return CorrelatedEvidence(found, changes, links, coverage, tuple(gaps))


class AttributeInvestigation:
    def execute(
        self,
        context: InvestigationContext,
        evidence: CorrelatedEvidence,
        *,
        knowledge_matches: tuple = (),
    ):
        result = rank(
            evidence.signals,
            evidence.changes,
            evidence.links,
            history_complete=all(
                item.status == "complete"
                for item in evidence.coverage
                if item.source in CHANGE_SOURCES
            ),
            limit=context.budget.candidates,
            knowledge_matches=knowledge_matches,
        )
        if any(item.status != "complete" for item in evidence.coverage):
            candidates = tuple(
                replace(item, eligible=False, missing=(*item.missing, "Complete evidence coverage"))
                if item.eligible
                else item
                for item in result.candidates
            )
            return replace(
                result,
                candidates=candidates,
                proposal=None,
                reason="incomplete_search_coverage" if result.proposal else result.reason,
                review_question=(
                    "Can you restore the sources with incomplete coverage?"
                    if result.proposal
                    else result.review_question
                ),
            )
        return result


class InvestigateIncident:
    def __init__(
        self,
        store: InvestigationStore,
        reliability: ReliabilityStore,
        command: IncidentCommand,
        correlate_stage: CorrelateInvestigation,
        clock: Clock,
        budget: InvestigationBudget,
        auto_start: bool,
        learning=None,
    ) -> None:
        self.store = store
        self.reliability = reliability
        self.command = command
        self.correlate_stage = correlate_stage
        self.attribute_stage = AttributeInvestigation()
        self.clock = clock
        self.budget = budget
        self.auto_start = auto_start
        self.learning = learning

    async def start(self, incident_id: str, dry_run: bool = False) -> dict:
        existing = await self.store.for_incident(incident_id)
        if existing is not None:
            return existing
        incident = await self.reliability.incident(incident_id)
        if incident is None:
            raise LookupError("Incident unavailable")
        evaluation = await self.reliability.evaluation(incident["evaluation_id"])
        if evaluation is None:
            raise LookupError("Detection evaluation unavailable")
        if dry_run:
            return {
                "incident_id": incident_id,
                "status": "dry_run",
                "evaluation_id": evaluation["id"],
            }
        return await self.store.queue(
            incident_id, {"incident": incident, "evaluation_id": evaluation["id"]}, self.clock.now()
        )

    async def detail(self, identity: str) -> dict | None:
        result = await self.store.get(identity)
        return result | {"events": await self.store.timeline(identity)} if result else None

    async def history(self, identity: str) -> dict | None:
        result = await self.store.for_incident(identity)
        return result | {"events": await self.store.timeline(result["id"])} if result else None

    async def review(self, incident: str, command: Review) -> dict:
        if command.role != "operator" or not command.actor.strip() or len(command.actor) > 200:
            raise ValidationError("An authorized operator identity is required")
        if not 8 <= len(command.rationale.strip()) <= 1000 or not 8 <= len(command.key) <= 128:
            raise ValidationError("A bounded rationale and idempotency key are required")
        if command.action not in {"confirm", "correct", "reject", "request_evidence"}:
            raise ValidationError("Unsupported attribution review decision")
        return await self.store.review(incident, command, self.clock.now())

    async def work_once(self) -> None:
        if self.auto_start and (identity := await self.store.eligible()):
            await self.start(identity)
        job = await self.store.claim(self.clock.now(), self.budget.seconds + 30)
        if job is None:
            return
        identity, incident_id, lease, evaluation_id = job
        incident = await self.command.handle(
            incident_id, "begin_attribution", "investigation-worker"
        )
        result = await self._investigate(identity, evaluation_id, incident.version)
        await self.store.finish(identity, lease, result, self.clock.now())

    async def _investigate(self, identity: str, evaluation_id: str, version: int) -> dict:
        job = await self.store.get(identity)
        evaluation = await self.reliability.evaluation(evaluation_id)
        if not job or not evaluation:
            raise LookupError("Investigation input unavailable")
        with trace_span(
            "investigation.run",
            new_trace=True,
            links=(
                job.get("trace_parent"),
                evaluation.get("trace_parent"),
            ),
            attributes={
                "prohori.incident_id": job["incident_id"],
                "prohori.investigation_id": identity,
                "prohori.evaluation_id": evaluation_id,
                "prohori.replay_id": evaluation["replay"],
                "prohori.provenance": "replay" if evaluation["replay"] else "observed",
            },
        ):
            return await self._correlate_and_attribute(job, evaluation, version)

    async def _correlate_and_attribute(self, job, evaluation, version):
        window = evaluation["window"]
        end = datetime.fromisoformat(window["end"])
        start = max(
            datetime.fromisoformat(window["start"]),
            end - timedelta(minutes=self.budget.signal_minutes),
        )
        edges = await self.store.topology()
        services = [evaluation["service"]]
        for service in services:
            for upstream, downstream, route in edges:
                if len(services) >= self.budget.services:
                    break
                if (
                    upstream == service
                    and downstream not in services
                    and (
                        service != evaluation["service"]
                        or not evaluation["route"]
                        or route == evaluation["route"]
                    )
                ):
                    services.append(downstream)
        observe = ObserveReliability.from_evaluation(evaluation)
        context = InvestigationContext(
            job["context"]["incident"] | {"version": version},
            evaluation,
            observe,
            tuple(edge for edge in edges if edge[0] in services and edge[1] in services),
            tuple(services),
            start,
            end,
            start - timedelta(hours=self.budget.history_hours),
            self.budget,
        )
        identifiers = {
            "prohori.incident_id": job["incident_id"],
            "prohori.investigation_id": job["id"],
            "prohori.evaluation_id": evaluation["id"],
            "prohori.replay_id": evaluation["replay"],
            "prohori.policy_version": evaluation["policy_version"],
            "prohori.provenance": "replay" if evaluation["replay"] else "observed",
        }
        with trace_span(
            "pipeline.correlate", attributes=identifiers | {"prohori.stage": "correlate"}
        ) as span:
            evidence = await self.correlate_stage.execute(context)
            span.set(**{"prohori.evidence_count": len(evidence.signals)})
            span.finish("evidence_gaps" if evidence.gaps else "correlated")
        base_decision = self.attribute_stage.execute(context, evidence)
        learning_payload: dict = {
            "advisories": [],
            "knowledge_matches": [],
            "retrieved_count": 0,
            "applied_count": 0,
            "rejected_count": 0,
            "ordering_changed": False,
            "trace_id": None,
            "policy": "advisory_only",
        }
        decision = base_decision
        if self.learning is not None:
            if hasattr(self.learning, "retrieve_and_revalidate"):
                with trace_span(
                    "pipeline.learn", attributes=identifiers | {"prohori.stage": "learn"}
                ) as learn_span:
                    retrieved = await self.learning.retrieve_and_revalidate(
                        incident_id=job["incident_id"],
                        investigation_id=job["id"],
                        services=context.services,
                        signals=evidence.signals,
                        changes=evidence.changes,
                        candidates=base_decision.candidates,
                        dependencies=context.dependencies,
                        coverage=evidence.coverage,
                        limit=5,
                        persist_records=False,
                    )
                    matches = retrieved["matches"]
                    if matches:
                        decision = self.attribute_stage.execute(
                            context, evidence, knowledge_matches=matches
                        )
                    ordering_changed = [c.id for c in base_decision.candidates] != [
                        c.id for c in decision.candidates
                    ]
                    if matches and hasattr(self.learning, "store"):
                        await self.learning.store.record_retrievals(
                            incident_id=job["incident_id"],
                            investigation_id=job["id"],
                            matches=matches,
                            ordering_changed=ordering_changed,
                            trace_id_val=trace_id(),
                            now=self.clock.now(),
                        )
                    prior = await self.learning.list_for_services(context.services)
                    advisories = match_prior_corrections(
                        context.services, decision.candidates, prior
                    )
                    applied_count = sum(1 for m in matches if m.corroborated_by_current_candidates)
                    rejected_count = sum(
                        1
                        for m in matches
                        if m.applicability
                        in {"contradicted_by_current_evidence", "missing_current_evidence"}
                    )
                    learning_payload = {
                        "advisories": [asdict(item) for item in advisories],
                        "knowledge_matches": [asdict(item) for item in matches],
                        "retrieved_count": len(matches) or len(advisories),
                        "applied_count": applied_count,
                        "rejected_count": rejected_count,
                        "ordering_changed": ordering_changed,
                        "trace_id": trace_id(),
                        "policy": "advisory_only",
                    }
                    learn_span.set(
                        **{
                            "prohori.advisory_count": learning_payload["retrieved_count"],
                            "prohori.applied_count": applied_count,
                            "prohori.ordering_changed": ordering_changed,
                        }
                    )
                    learn_span.finish(
                        "advisory_retrieved"
                        if learning_payload["retrieved_count"]
                        else "no_prior_correction"
                    )
            else:
                with trace_span(
                    "pipeline.learn", attributes=identifiers | {"prohori.stage": "learn"}
                ) as learn_span:
                    prior = await self.learning.list_for_services(context.services)
                    advisories = match_prior_corrections(
                        context.services, decision.candidates, prior
                    )
                    learning_payload = {
                        "advisories": [asdict(item) for item in advisories],
                        "knowledge_matches": [],
                        "retrieved_count": len(advisories),
                        "applied_count": 0,
                        "rejected_count": 0,
                        "ordering_changed": False,
                        "trace_id": trace_id(),
                        "policy": "advisory_only",
                    }
                    learn_span.set(**{"prohori.advisory_count": len(advisories)})
                    learn_span.finish("advisory_retrieved" if advisories else "no_prior_correction")

        with trace_span(
            "pipeline.attribute", attributes=identifiers | {"prohori.stage": "attribute"}
        ) as span:
            span.set(
                **{
                    "prohori.evidence_count": len(evidence.signals),
                    "prohori.candidate_count": len(decision.candidates),
                    "prohori.policy_version": MECHANISM_POLICY_VERSION,
                }
            )
            span.finish("proposed" if decision.proposal else "abstained", reason=decision.reason)
        graph = [
            GraphRelationship(link.left, link.right, "CORRELATES_WITH", link.basis)
            for link in evidence.links
        ]
        graph.extend(
            GraphRelationship(f"service:{upstream}", f"service:{downstream}", "CALLS", route)
            for upstream, downstream, route in context.dependencies
        )
        graph.extend(
            GraphRelationship(item.id, f"service:{item.service}", "OBSERVED_IN", item.source)
            for item in evidence.signals
        )
        for candidate in decision.candidates:
            if candidate.change_id:
                graph.append(
                    GraphRelationship(
                        candidate.change_id, candidate.id, "POTENTIALLY_CAUSES", candidate.mechanism
                    )
                )
            graph.extend(
                GraphRelationship(
                    identity,
                    candidate.id,
                    "CONTRADICTS" if identity in candidate.contradictions else "SUPPORTS",
                    candidate.mechanism,
                )
                for identity in sorted(set(candidate.evidence) | set(candidate.contradictions))
            )
        compact_evaluation = {
            key: value
            for key, value in evaluation.items()
            if key not in {"evidence_ids", "attempts"}
        }
        compact_evaluation["evidence_ids"] = evaluation["evidence_ids"][: self.budget.records]
        return serial(
            {
                "context": {
                    "incident": context.incident,
                    "evaluation": compact_evaluation,
                    "dependencies": context.dependencies,
                    "services": context.services,
                    "observe_status": observe.status,
                    "budget": asdict(self.budget),
                },
                "correlation": asdict(evidence),
                "graph": [asdict(edge) for edge in graph],
                "mechanism_policy_version": MECHANISM_POLICY_VERSION,
                "decision": asdict(decision),
                "learning": learning_payload,
                **(
                    {"trace_parent": trace_parent(), "trace_id": trace_id()}
                    if trace_parent()
                    else {}
                ),
            }
        )
