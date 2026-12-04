# Failure mechanisms

The classifier uses status, Envoy flags, reporter, exact target and linked telemetry. A configuration
proposal additionally requires appropriate before/after values and an effective time preceding onset.

| Mechanism | Evidence considered |
|---|---|
| Pending-request overflow | Source-side `503/UO`, positive `upstream_rq_pending_overflow`, exact CLIENT span, verified pending-limit reduction |
| Connection queue pressure | `upstream_cx_overflow` and `maxConnections` can support context for a concurrent pending-limit change |
| Host ejection | Source-side `503/UH`, linked ejection metric and caller span |
| Deadline exceeded | Source-side `504/UT`, linked timeout metric and caller span, shorter supported route timeout |
| Rate-limit shedding | Source-side `429/RL`, linked rate-limit metric and caller span, applicable flag or limit delta |
| Application or database failure | Caller and destination logs, CLIENT and SERVER spans and positive mechanism metric. Database attribution also requires a linked pool-exhaustion span. |

The organizer's Part II errata governs Scenario A. A connection cap change from 200 to 20 contributes
queue pressure. HTTP 503 requires pending-request rejection evidence. The development pending limit
of 100 to 10 comes from the bundled local snapshots. HTTP/2, ambient waypoints, longer delayed-load
validation, endpoint variants and a separate initiating-versus-sustaining retry analysis remain open.
