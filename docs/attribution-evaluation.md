# Attribution Evaluation & R14 Metrics

**No model retraining performed.** Ground-truth expected labels in `EVALUATION_DATASET_V1` (`kolapata-eval-v1`, provenance `specification-derived`) are withheld from `correlate`, `rank`, retrieval, and candidate generation during evaluation runs.

## 1. Reproducible Evaluation Dataset (`kolapata-eval-v1`)
Executed via `POST /api/v1/learning/evaluations` (operator-authorized) and persisted in `learning_evaluations`:
1. `eval-case-pool-overflow`: Supported `DestinationRule` pending-request overflow (`503 UO`).
2. `eval-case-host-ejection`: Supported `DestinationRule` outlier detection (`503 UH`).
3. `eval-case-feature-flag`: Supported non-Git `FeatureFlag` shedding (`429 RL`).
4. `eval-case-db-saturation`: Supported upstream PostgreSQL saturation (`dependency_saturation`).
5. `eval-case-baseline-competing`: Baseline equal-score competing changes (`DestinationRule` vs `FeatureFlag`) *without* prior knowledge -> `abstained_tie`.
6. `eval-case-post-correction-reuse`: Distinct service (`checkout-api -> fx-rates-service`) *with* retrieved verified pool-overflow knowledge -> retrieves & applies `pending_request_overflow` (`ordering_changed=True`).
7. `eval-case-negative-contradiction`: Superficially similar change (`DestinationRule` present) where current telemetry proves `dependency_saturation` -> prior pool knowledge rejected as `contradicted_by_current_evidence`, validates DB saturation.
8. `eval-case-missing-evidence-abstention`: Blind-spot case with missing caller trace + incomplete git coverage while prior knowledge exists -> abstains (`proposal=None`), refusing historical evidence reuse.

## 2. Exact Formulas & Denominators (`evaluate_attribution_quality`)
- **Attribution Precision**: `correct_predictions / exact_predictions` (`None` / `"undefined_insufficient_data"` when `exact_predictions == 0`; abstentions and unreviewed cases are never counted as correct).
- **Coverage**: `exact_predictions / ground_truth_cases`.
- **Abstention Rate**: `abstentions / ground_truth_cases`.
- **Correct Abstention Rate**: `appropriate_abstentions / insufficient_evidence_ground_truth_cases`.
- **Unsupported Attribution Rate**: `unsupported_exact_attempts / exact_predictions`.
- **Evidence-Path Completeness (`evaluate_evidence_path`)**: Checks 8 components (`current_metric`, `current_log`, `current_trace`, `exact_correlation`, `change_evidence`, `exact_configuration_identity`, `mechanism_support`, `counter_evidence_and_coverage_assessed`). Only paths passing all 8 components score `complete`; partial sets score `partial` with missing components listed explicitly.
