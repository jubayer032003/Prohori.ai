# ADR 001: Hexagonal Modular Monolith

- Status: Accepted
- Date: 2026-12-04

## Context

PROHORI.AI must integrate heterogeneous telemetry, reasoning, Git, notification and persistence implementations while a small hackathon team delivers one coherent application. The domain contains safety-critical arithmetic, attribution, lifecycle and guardrails that must remain testable without infrastructure. The API and background worker must share code and state without becoming independently deployed microservices.

## Decision

Use a hexagonal modular monolith. The framework-free domain owns entities, policy and ports. Application modules orchestrate the eight-stage workflow. Driving adapters (FastAPI now; UI through HTTP) invoke application use cases. Driven adapters implement domain-owned protocols. A dedicated composition root selects concrete adapters from configuration. API and worker are separate processes built from the same package and PostgreSQL is the shared durable boundary.

Dependency direction is `driving adapter -> application -> domain`; driven adapters depend inward on domain ports. An AST architecture test rejects forbidden imports from the domain.

## Consequences

- Domain behavior can be tested without FastAPI, SQLAlchemy, telemetry or model SDKs.
- Fixture/live/fault adapters can swap without changing incident policy.
- One deployment artifact reduces hackathon operational cost while separate entry points preserve worker isolation.
- Module boundaries require deliberate transaction ownership and cannot be replaced by folder naming alone.
- If independent scaling later becomes necessary, ports and outbox events provide extraction seams without committing to microservices now.
