# Remediation requirement mapping

| Requirement | Integration |
|---|---|
| R4, R5 | Consume the existing authorization and enforce revision preconditions before simulated mutations. |
| R6 | Keep execution, verification and human closure separate in the existing incident lifecycle. |
| R11 | Order review, CI, desired revision and applied revision in a durable compensating Saga. |
| R12 | Check applied cause removal independently from a complete post-change SLO hold window. |

The development adapter targets an isolated PostgreSQL simulator. Execution is opt-in. Authorization
from a file snapshot does not match a PostgreSQL target provenance and cannot execute.
