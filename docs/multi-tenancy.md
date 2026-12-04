# Customer Scope and Multi-Tenancy

Customer ownership is `User -> Workspace -> Project -> Environment -> Service`. Service identity is project-scoped: two projects may both report `service.name=payment-api` without sharing a canonical service, telemetry, incident, investigation, learning record, or usage record.

Only the server-side ingestion-key lookup establishes trusted scope. Caller-supplied tenant headers, project identifiers, and reserved `prohori.*` resource attributes are untrusted and overwritten. Browser/API project identifiers are also checked against authenticated membership on every request; UI navigation and cache keys are not authorization controls.

The built-in Scenario Lab uses a separate legacy scope (`project_id IS NULL`) and must not appear in customer project queries. Ingestion credentials are not operational credentials and cannot approve, investigate, remediate, or read data.

Release acceptance requires two projects using the same logical service name and negative tests for invalid/revoked keys, forged scope, and cross-project telemetry, incident, investigation, and learning access. Until that live gate passes, the deployment must be described as local development integration rather than public multi-tenant SaaS readiness.
