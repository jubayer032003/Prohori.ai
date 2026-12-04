# Agent tool boundary

`GET /api/v1/agent/tools` shows the registered names, input descriptions, resource limits and
current permission status. The model can read the frozen incident/evaluation and its dependency,
merchant and replica scopes. Metric, log and trace tools read the original investigation window.
Change tools read the four scoped source histories and exact configuration field differences.
Evidence and correlation tools only resolve identities present in the investigation.

`validate_attribution` requires an eligible Phase 4 candidate and previously retrieved, compatible
metric, log and trace evidence. Exact field paths and values come from the vetted change record.
The model cannot submit custom replacement fields. `propose_attribution` creates an operator
checkpoint. `propose_remediation` packages a review-only proposal to restore verified previous
values with safety checks and verification expectations. The same gateway enforces argument
shape, identity scope, result caps, budget, duplicate calls and autonomy.
