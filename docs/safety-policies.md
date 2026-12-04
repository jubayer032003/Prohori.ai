# Safety requirement mapping

| Requirement | Phase 6 boundary |
|---|---|
| R2, R3 | Existing deterministic candidate validation and persisted evaluation impact constrain the action. |
| R4 | Exact field restoration is evaluated by the ordered safety chain. |
| R5 | Versioned human review, idempotency and revocable authorization bind the intended operation. |
| R6, R11 | Authorization is a handoff to later execution, verification and closure phases. |
| R15, R16 | Agent proposals have no authorization authority. Controls and evidence validation run independently. |

Part II §19 specifies human recency, emergency protection, self-heal ownership, sync window,
idempotency, blast radius, autonomy, then approval. Evidence, action allowlist, identity,
freshness and compensation are preconditions to that sequence. Part I R5 specifies 30 minutes
for human recency and independent protection for declared emergency changes.
