# Error budgets and burn

Allowed failures are population × (1 − objective). Remaining allowance subtracts observed
failures and may be negative. Consumption divides observed failures by the fractional allowance.
The evaluator compares rational values before converting them to decimal strings for display.

Occurrences are request-weighted. Timeslices classify each adequately populated slice against
the slice target and apply the budget objective to those slices. Missing or low-traffic slices
make the full budget unavailable. Missing history cannot establish an observed 30-day budget.

Burn is observed errors / eligible requests / (1 − objective). Each configured tier compares
the two windows independently using inclusive thresholds. A confirmed tier requires both valid
windows. Policy overrides are kept in the immutable evaluation snapshot and participate in its
version hash. Reuse the evaluation timestamp to compare the same observation set.

Read or replace per-service default overrides at `/api/v1/slo/policies/{service}`. Policy
replacement defaults to validation-only. Saved defaults affect subsequent runs and recorded
evaluations retain their original policy snapshot. Set `PROHORI_SLO_SCHEDULED_SERVICES` to
an explicit JSON list and `PROHORI_SLO_SCHEDULE_MINUTES` to enable worker scheduling.
Scheduling defaults to disabled.

For a recorded whole-service live evaluation, `GET /api/v1/slo/evaluations/{id}/rules` returns
a Prometheus rules document. Configure Prometheus to scrape the API's `/api/v1/slo/prometheus`
endpoint. The rules read the evaluator's validated tier decisions and require a decision
less than five minutes old. They do not repeat the exclusion logic in PromQL or page from
fixture replay. Install the generated rules separately in a Prometheus deployment.
