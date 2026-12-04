# Phase 10 Specification — Evidence-Grounded Operational Learning & Attribution Calibration (R14)

## 1. Mission & Scope
Phase 10 completes the eighth stage (**Learn**) of PROHORI.AI's incident lifecycle:

`Collect -> Observe -> Correlate -> Attribute -> Decide -> Remediate -> Verify -> Learn`

**No model retraining performed.** Phase 10 implements deterministic, evidence-grounded operational learning from human feedback and recovery outcomes without fine-tuning `openai/gpt-oss-120b` or introducing vector databases / ML training infrastructure.

## 2. Core Principles
1. **Strict Evidence-vs-Knowledge Boundary**: Historical knowledge is strictly **advisory context**. Historical evidence identifiers are never promoted into current incident evidence, never alter `candidate.eligible`, and never outrank stronger current evidence.
2. **Preserve Original Decisions & History**: Original investigations, proposals, rankings, and prior reviews remain immutable; human decisions (`CONFIRMED`, `REJECTED`, `CORRECTED`, `INSUFFICIENT_EVIDENCE`) append versioned records.
3. **Deterministic Eligibility & Anti-Poisoning**: Corrections are checked outside the model for operator authority, provenance, multi-signal coverage (`metric`, `log`, `trace`), lack of unresolved contradictions, exact target alignment, and prompt-injection/secret hygiene.
4. **Honest Measurement (`R14`)**: Attribution precision, abstention quality, evidence-path validity, and ordinal confidence bands use exact denominators, return `undefined_insufficient_data` when no evaluated predictions exist, and never claim calibrated probabilities on small ordinal samples.
5. **No Autonomous Authority**: Prior operational knowledge or verified recovery outcomes never bypass deterministic safety guards or grant auto-remediation privileges.

## 3. Architecture Mapping
- **Domain (`domain/learning.py`, `domain/attribution/investigation.py`)**: Feedback decisions, eligibility rules, `OperationalKnowledge` (`causal_mechanism`, `negative_knowledge`, `recovery_outcome`), cross-service retrieval with current-evidence revalidation, `rank()` same-score advisory tie-breaking, evidence-path completeness, R14 quality metrics, and post-incident review builder. Framework-free.
- **Persistence (`migrations/versions/20261205_0012_operational_learning.py`, `adapters/persistence/learning.py`, `models.py`)**: Shared PostgreSQL tables `operational_knowledge`, `learning_retrievals`, and `learning_evaluations`, idempotent event-store & transactional outbox emission, version supersession, and invalidation.
- **Application (`application/learning.py`, `application/investigation.py`, `application/agent/tools.py`, `application/scenarios.py`)**: `LearningService`, `EVALUATION_DATASET_V1` (`kolapata-eval-v1`), bounded read-only agent tool `retrieve_operational_knowledge`, `RulesReasoning` integration, Prometheus metrics, and OTel Collector -> Tempo tracing.
- **UI & API (`api/learning.py`, `frontend/src/pages/Learning.tsx`, `IncidentWorkspace.tsx`, `ScenarioRunDetail.tsx`)**: Four-tab Learning & Calibration workspace, operator-protected dataset runner & invalidation, historical knowledge advisory cards, and R14 Post-Incident Review view.
