# Phase 11 Learning Quality Improvement & Provider Evaluation

**Dataset Version:** `kolapata-eval-v2` (`provenance: "specification-derived"`)
**Live Evaluation ID:** `eval-f1a3e872540039ea6c194f02`
**Tempo Evaluation Trace:** `e21f55e74d08d317c33b4067ef52be3a`
**Model Retraining:** **None (`model_retraining=false`)** — `openai/gpt-oss-120b` weights are never modified.

---

## 1. Root-Cause Diagnosis & Resolution of Phase 10 Abstentions

In `kolapata-eval-v1` (8 cases), 3 inappropriate abstentions were observed:
1. **`eval-case-db-saturation` (`changes=()`)**: `domain/attribution/investigation.py:rank()` required `len(ordered) > 1` unconditionally. A verified non-change mechanism (`change_id is None`, `dependency_saturation` or `application_failure`) with `history_complete=True` (all 4 change sources confirmed empty) had `len(ordered) == 1` and abstained unnecessarily. Fixed in `rank()` cleanly (`len(ordered) > 1 or eligible[0].change_id is None` while keeping considered-alternative enforcement for change-based candidates).
2. **`eval-case-negative-contradiction`**: `correlate()` only linked two logs sharing `request_id`/`trace_id` when `left.service != right.service`, missing same-service `source`/`destination` reporter pairs, and the test signal fixture placed both logs on the same service. Updated `correlate()` to also link `left.attributes.get("reporter") != right.attributes.get("reporter")`, and modeled realistic caller (`payments-api`) -> upstream (`settlement-service`) -> DB (`settlement-postgres-db`) spans.
3. **`eval-case-baseline-competing`**: Retained intentionally as the pre-learning equal-score competing-candidate baseline (`abstained_tie`) so Before-vs-After knowledge tie-breaking remains strictly measurable (`eval-case-post-correction-reuse` resolves to `pending_request_overflow` after retrieving `know-eval-pool-overflow-v1`).

## 2. Measured `kolapata-eval-v2` Metrics (14 Independent Cases)

| Metric | `kolapata-eval-v1` (Phase 10) | `kolapata-eval-v2` (Phase 11) |
|---|---:|---:|
| Total ground-truth cases | 8 | **14** |
| Exact predictions / Correct predictions | 4 / 4 | **10 / 10** |
| Incorrect exact predictions | 0 | **0** |
| Appropriate abstentions | 1 | **3** |
| Inappropriate abstentions | 3 | **1** (intentional pre-learning tie baseline) |
| Attribution Precision | 100.0% (`1.0`) | **100.0% (`1.0`)** |
| Coverage (predicted / total) | 50.0% (`0.50`) | **71.43% (`0.7143`)** |
| Correct Abstention Rate | 100.0% (`1.0`) | **100.0% (`1.0`)** |
| Unsupported Attribution Rate | **0.0%** | **0.0%** |
| Evidence-Path Completeness | 75.0% (`6/8`) | **78.57% (`11/14`)** |
| Model Retraining Performed | `false` | **`false`** |

**Calibration Boundary:** Candidate scores are deterministic ordinal heuristics (`0–5`), not statistical probabilities; Brier Score and Expected Calibration Error remain `null` until large-sample evaluation exists.

## 3. Controlled Live AI (`groq / openai/gpt-oss-120b`) Observation

- Executed `--scenario I --mode live_ai` (`run-i-53b57fba00594561`, `PASS 3/3`), adding `facts.completed_calls` duplicate-prevention hints in `application/agent/runtime.py` and compact instructions in `adapters/reasoning/providers.py`.
- Session `agent-4eff1c5942834fdba6e123b16328a5e7` executed 4 non-duplicate Groq tool steps (`query_metrics` -> `query_logs` -> `search_traces` -> `inspect_evidence_gaps`, `using_fallback=false`, `actual_input_tokens=7,144`, `actual_output_tokens=162`, `actual_reasoning_tokens=58`, `actual_total_tokens=7,306`, `charged_provider_tokens=9,834`, `rate_limited_events=1`), encountered one `invalid_model_response`, and halted cleanly at `provider_token_reservation_limit`.
- **Honest Finding:** Across Phase 5.1 (`agent-958632f9ad994f7fada0f9434372de27` pure-Groq blind-spot completion; `agent-e1c37ae9bd174432872fbe076296f109` Groq + rules fallback) and Phase 11 (`agent-4eff1c5942834fdba6e123b16328a5e7`), pure-Groq execution of full 8-turn exact overflow attribution without fallback remains constrained by the Groq free-tier `8,000 TPM` / `12,000 total_tokens` reservation envelope.
