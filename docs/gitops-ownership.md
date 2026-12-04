# GitOps ownership

The authority requires an exact, fresh controller-owned revision reached through Git, no known
drift, an allowed sync window and an idle reconciliation state. A direct patch on a GitOps-owned
object fails the ownership guard. Missing ownership information fails closed. These checks use a
development export in Phase 6. Controller-native sync and reconciliation belong to the Phase 7 Saga.

Phase 7 adds a PostgreSQL simulator with separate staged and applied revisions. It refuses a direct
patch path. Native controller integration is still pending. [GitOps remediation](gitops-remediation.md)
