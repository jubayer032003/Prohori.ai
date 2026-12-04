# Calibration & Confidence Semantics

**No model retraining performed.** PROHORI.AI preserves the honest confidence specification rule (`Section 7` and `R14`): synthetic percentages or heuristic ranking numbers are **never** misrepresented as calibrated probabilities.

## 1. Current Scoring Representation
- Deterministic causal ranking (`domain/attribution/investigation.py`) computes an integer **ordinal heuristic score (`0–5`)** counting satisfied independent evidence checks (exact object match, changed relevant field, effective time prior to onset, linked metric/log/trace, complete four-source search coverage, minus contradiction penalties).
- Retrieval matching counts overlapping structural features (`mechanism`, `response_flags`, `reporter_direction`, `resource_kind`, `field_paths`, `metric_patterns`, `change_sources`) strictly for bounded advisory sorting.

## 2. Confidence Band Evaluation
Because candidate scores are ordinal heuristics and development evaluation samples (`kolapata-eval-v1`: `8` cases) are small:
- `confidence_evaluation.calibrated_probabilities_available = False`
- `brier_score = None`, `expected_calibration_error = None`
- Reported metrics group observations into **ordinal evidence-quality bands** with explicit sample size (`sample_size`) and observed accuracy (`correct_count / sample_size`):
  - `high_ordinal (score>=4, eligible)`
  - `low_or_competing (eligible, score<4 or tied)`
  - `abstained_insufficient`
- Live measured results on `eval-4b866d6469e590270f22ab38` (`8` specification-derived cases): `high_ordinal`: `4/4` (`1.0`); `abstained_insufficient`: `4` cases (`1` appropriate abstention, `3` inappropriate abstentions where `eval-case-baseline-competing` & `eval-case-negative-contradiction` / `db-saturation` abstained cleanly or required disambiguation; observed accuracy reported transparently as `0.25` without hiding failures).
