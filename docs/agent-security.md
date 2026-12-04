# Agent security

Provider messages separate trusted tool definitions and instructions from untrusted incident facts
and tool results. Known credential patterns and sensitive fields are redacted before persistence or
model input. Suspicious evidence can appear in the audit trail as data. Provider output can choose
one registered request. Unsupported argument keys, requests outside the service or evidence scope,
invented evidence and unauthorized tools are refused by the gateway.

The operator control record is consulted before reserving a model call, before reserving a tool and
when committing results or a proposal. The emergency switch immediately exposes effective L0 and
invalidates any in-flight control version. A running read can finish; its stale results cannot
become a proposal. Sessions start with a ceiling. A later control change cannot silently raise
the authority of an already queued session. Approvals expire without authority to act.

Demo operator identity uses the existing development token. The agent's executable capabilities
are scoped reads, validation and internal review. L1 adds proposals. L2 and L3 expose the official
levels while infrastructure execution awaits the Phase 6 safety chain and the Phase 7 Saga.
