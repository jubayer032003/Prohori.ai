# Reliability evaluation

`POST /api/v1/slo/evaluate` reads stored canonical observations for an exact service and optional
route and replay session. Live scope excludes fixture replay rows. A replay without an explicit
end time uses its recorded coverage boundary or its completion timestamp. Live evaluations use
the injected UTC clock. Windows are half-open `[start, end)`.

Identity uses source or replay context, service, route and request ID. One standalone record can
state its own result. A sequence with retries requires contiguous attempts and an explicit final
record. A successful final attempt makes the logical request successful even if an earlier attempt
failed. Ambiguous results create gaps. Attempt metrics still retain the internal failures.

Each observed attempt is counted once in exclusion reporting. Precedence is non-edge, active
canary, mesh-local limiter and duplicate retry. The limiter requires positive limiter evidence
such as response flag `RL`. A general mesh rejection cannot establish shedding. Disable one
rule to calculate the counterfactual against the other active rules.

Availability is successful eligible logical requests divided by all eligible logical requests.
A partial window can report its observed proportion. Confirmed alerts require declared full
coverage and enough eligible traffic. Missing durations are counted separately. p50, p95 and p99
use nearest rank for measured request durations. The histogram helper uses interpolation and
returns undefined when the requested percentile falls in the overflow bucket.

The counter endpoint `GET /api/v1/slo/counters/{service}?route=...` reads paired cumulative
`request_counter` observations. `eligible-v1` declares that the upstream producer already
applied logical-request and exclusion rules. Each one-minute interval needs both endpoints.
Reset intervals, spaced-out scrapes and conflicting samples become gaps. Counter-derived results
do not provide exclusion counterfactuals. Live metric collection cannot imply eligible-v1.

Merchant counts are scoped to the same eligible population. Unknown merchant IDs are counted
separately. At most 100 merchant rows are returned, ranked by failed requests.
