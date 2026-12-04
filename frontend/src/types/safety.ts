export interface SafetyEvaluation {
  trace_id?: string;
  id: string;
  version: number;
  proposal: {
    incident_id: string;
    target: { kind: string; namespace: string; name: string };
    revision: string | null;
    digest: string;
    provenance: string;
    fields: Array<{ path: string[]; before: number; after: number }>;
  };
  decision: {
    status: string;
    risk?: string;
    policy_version: string;
    evaluated_at?: string;
    guards: Array<{ id: string; outcome: string; reason: string }>;
    authorization: { expires_at: string } | null;
  };
  approval: { status: string; expires_at: string; actor?: string; rationale?: string } | null;
}
