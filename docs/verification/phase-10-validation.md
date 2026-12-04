# Phase 10 Validation Record (R14 Operational Learning)

**Verified:** 2026-12-05 (Asia/Dhaka, UTC+6)
**Base Checkpoint:** `phase-9-product-verified` (`5082d02af72b5d381dbef8a7d2b4337aee37f6f8`) -> **Phase 10 R14 Operational Learning**
**Model Retraining:** **None (`model_retraining=false`)**

## 1. Automated Test, Lint & Build Results

- **Backend Default + PostgreSQL Integration (`TEST_DATABASE_URL`, Alembic `20261205_0012`)**:
  - `pytest backend/tests -q --disable-warnings`: **164 passed, 6 skipped, 0 failed, 0 errors** (`28.16s`).
  - Opt-in live stack check (`TELEMETRY_INTEGRATION=1` + `TEST_DATABASE_URL` against running HA Compose stack): `test_telemetry_pipeline.py` + `test_reliability_pipeline.py` -> **3 passed, 0 failed** (`10.03s`). With `TELEMETRY_INTEGRATION=1` enabled, **167 passed, 3 skipped, 0 failed** (remaining 3 skipped checks in `test_monitoring_autonomy.py` & `test_monitoring_history.py` require dedicated `MONITORING_INTEGRATION=1` / `MONITORING_HISTORY=1` standalone collector/worker runs).
  - Architecture check (`test_domain_boundaries.py`): Passed (`domain/` imports stdlib + domain modules only).
  - Ruff (`backend scripts`): `ruff check` = `All checks passed!`; `ruff format --check` = `163 files already formatted`.
- **Frontend Tests, Lint & Build (`frontend/`)**:
  - `pnpm.cmd test` (Vitest `5.1.2`): **Test Files 4 passed (4), Tests 14 passed (14)** (`3.64s`), adding [learning.test.tsx](file:///f:/Prohori.ai/frontend/src/__tests__/learning.test.tsx).
  - `pnpm.cmd typecheck`: **0 errors**; `pnpm.cmd lint`: **0 errors, 0 warnings**; `pnpm.cmd build`: Passed cleanly (`Learning-CZLP1w4m.js` `20.36 kB`, `IncidentWorkspace-DZ1IM43h.js` `29.03 kB`, `index-CyyfRyuo.js` `360.84 kB`).

## 2. Live End-to-End Learning, Multi-Replica, Tempo & Prometheus Evidence

1. **Reproducible Evaluation Dataset (`POST /api/v1/learning/evaluations`)**:
   - **Evaluation ID**: `eval-4b866d6469e590270f22ab38` (`dataset: kolapata-eval-v1`, `provenance: specification-derived`).
   - **Measured Results**: `8` ground-truth cases, `4` exact predictions (`4` correct, `0` incorrect), `4` abstentions (`1` appropriate abstention, `3` inappropriate), `attribution_precision = 1.0`, `abstention_rate = 0.5`, `coverage = 0.5`, `unsupported_attribution_rate = 0.0`, `evidence_path_completeness_rate = 0.75` (`6 complete, 2 partial`), `model_retraining = false`.
   - **Before-and-After Comparison**: `eval-case-baseline-competing` (`abstained_tie`) -> `eval-case-post-correction-reuse` (`pending_request_overflow`, `knowledge_retrieved=true`, `ordering_changed=true`, `correct_after_learning=true`).
   - **Tempo Evaluation Trace**: `25e20a3c16587179750031e8a92ea959` (`['learn.evaluate_dataset']`).
2. **Human Correction -> Knowledge Creation -> Replica Consistency**:
   - **Source Run**: Scenario I (`run-i-5b53463ef8b04a35`, `incident-76843bc4b0094e5e9220afd666049e3a`) corrected to `da6b1a29484a2de811ffd699bdb29661` (`pending_request_overflow`).
   - **Created Knowledge**: `know-79576bbab2cb2cc423b5673e` (`version: 1`, `eligibility: ELIGIBLE`), verified visible across both HAProxy replicas (`instances_seen: ['api-a', 'api-b']`).
   - **Tempo Correction Trace**: `444b12126c08dfbe9858050a8ffe32f0` (`['learn.validate_correction', 'learn.create_knowledge', 'pipeline.learn', 'POST /api/v1/incidents/{incident_id}/attribution/{action}']`).
3. **Distinct Subsequent Incident Cross-Incident Reuse (`Scenario J`)**:
   - **Run / Incident**: `run-j-e9fc217a31fb4b5f` / `incident-9759e8f058e048f8bb34c78c6366959f` (`inv-24ad5d5ecf574ed98b026bb517b675e9`).
   - **Retrieval Record**: `ret-3b963d03a3fc47b2b0d5b6169069d304` -> `know-79576bbab2cb2cc423b5673e` (`v1`, `outcome: applied`, `applicability: applicable_advisory`, `corroborated_by_current_candidates: true`, `advisory_only: true`, `7` matching structural features, `3` historical evidence refs kept isolated).
   - **Post-Incident Review**: `evidence_path_validity: complete`, `historical_retrievals_count: 1`, `model_retraining: false`.
   - **Tempo Retrieval Trace**: `42af61f2424bf34cbeb345b1a61ef0bd` (`['pipeline.correlate', 'learn.revalidate_applicability', 'learn.retrieve_knowledge', 'pipeline.learn', 'pipeline.attribute', 'investigation.run']`).
4. **Flagship Suite & Self-Observability**:
   - `scripts/run-scenarios.ps1 -Suite flagship -Mode deterministic`: **9 / 9 PASS** (`A`, `F`, `G`, `H`, `I`, `M`, `P`, `Q`, `R`), controls verified back at `autonomy=L0`, `effective=L0`, `stopped=False`.
   - `/metrics` post-flagship exposed live `prohori_learning_*` series: `corrections_recorded=9`, `corrections_validated=6`, `knowledge_eligible=5`, `knowledge_superseded=4`, `knowledge_retrievals=34`, `knowledge_applied=29`, `knowledge_rejected_missing_evidence=5`, `evaluations_completed=1`.

## 3. Live Browser Verification (`http://localhost:5173`)
- **Viewports & Themes**: `#learning` verified at `1440x900` (Dark & Light themes) and `390x844` mobile (zero overflow, `body`/`main` width `380px`).
- **Interactive Tabs & Flows**: Verified KPI strip, Knowledge Library drawer (`know-bcd6e47b5fb28fbb5ab5d27e`), Human Feedback History, Learning Activity (`applied` + `rejected_missing_evidence`), Evaluation & Calibration (`kolapata-eval-v1`, Before-and-After panel, Recharts bar chart), `#incidents/incident-9759e8f058e048f8bb34c78c6366959f` Historical Operational Knowledge advisory panel + R14 Post-Incident Review, `#traces/42af61f2424bf34cbeb345b1a61ef0bd` Learn waterfall, and `#scenario-lab` (`18/18` ready, `L0`, Stop OFF).
- **Console / Network**: `0` console errors, `0` HTTP responses `>= 400` across `50` requests.
