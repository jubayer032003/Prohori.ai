export interface Saga {
  trace_id?: string;
  id: string;
  proposal_id: string;
  version: number;
  status: string;
  provenance: string;
  authorization: {
    incident_id: string;
    revision: string;
    approval_id: string;
    target: { kind: string; namespace: string; name: string };
    fields: { path: string[]; before: number; after: number }[];
  };
  pull_request: { status: string; reviewer?: string };
  ci?: string;
  sync?: string;
  desired_revision?: string;
  applied_revision?: string;
  reason?: string;
  verification?: {
    status: string;
    cause_removed: boolean;
    symptoms_resolved: boolean | null;
    sustaining_mechanism?: string | null;
    at: string;
    hold_seconds: number;
    evidence_ids: string[];
    window: {
      start: string;
      end: string;
      eligible: number;
      failed: number;
      sli: string | null;
      burn: string | null;
      coverage_seconds: number;
    } | null;
  };
  events?: { kind: string; at: string; version: number; details: { reason?: string; status: string; trace_id?: string } }[];
}
