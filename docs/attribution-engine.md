# Attribution engine

`InvestigateIncident` queues one initial investigation per incident. A worker leases the queue row,
reuses the `begin_attribution` command, and creates a context from the frozen incident snapshot and
persisted evaluation. It uses the existing Observe result shape, then runs `CorrelateInvestigation`
and `AttributeInvestigation`. A persisted proposal awaits human review. Abstention enters
`NEEDS_REVIEW`. Investigation state, stage outcome, event and outbox entries are committed together.
Expired leases are reclaimable and late completion with an obsolete lease is ignored.

The default limits are five service identities, 40 records per signal and change source, 30 minutes
of telemetry, 24 hours of change history, 20 candidates, an 18-second retrieval deadline and three
lease attempts. Settings can tighten or extend these within validated bounds. Set
`PROHORI_INVESTIGATION_AUTO_START=true` for the worker to enqueue operator-notifiable detected incidents.

Candidates compare exact identity, relevant field changes, effective time, compatible linked
observations and contradictory evidence. Candidate scores are ordinal heuristics. The proposal
requires one eligible candidate, a considered alternative and complete required source coverage.
The API reports abstention with the known evidence and a specific next question. Phase 5 can use
`InvestigationContext`, `CorrelatedEvidence`, `ChangeScope`, `Signal`, `Decision` and `Review`.
The existing `Reasoning` port is available for the future model adapter. A complete agent tool
registry, trajectory and model-output guardrail integration remain open.

In Phase 10 (`R14`), `rank(..., knowledge_matches=())` accepts optional validated historical
operational knowledge entries strictly as an equal-score tie-breaker among already `eligible`
candidates. Historical knowledge never elevates an ineligible candidate, modifies `evidence_ids`,
or triggers model retraining (`No model retraining performed`).
