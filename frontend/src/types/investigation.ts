export interface FieldChange {
  path: string[];
  operation: string;
  before: unknown;
  after: unknown;
}
export interface Change {
  id: string;
  source: string;
  object: { kind: string; namespace: string; name: string; service: string };
  fields: FieldChange[];
  effective_at: string | null;
  provenance: string;
  locator: string;
  metadata: Record<string, string | boolean>;
}
export interface Candidate {
  id: string;
  change_id: string | null;
  target: string | null;
  mechanism: string;
  fields: FieldChange[];
  evidence: string[];
  contradictions: string[];
  missing: string[];
  reasons: string[];
  eligible: boolean;
}
export interface Signal {
  id: string;
  kind: string;
  source: string;
  locator: string;
  provenance: string;
  service: string;
  at: string | null;
  attributes: Record<string, string | number>;
}
export interface Investigation {
  trace_id?: string;
  id: string;
  incident_id: string;
  status: string;
  version: number;
  created_at: string;
  completed_at?: string;
  events?: Array<{ type: string; at: string; version: number }>;
  error?: string;
  context: {
    incident: { condition: string; service: string; detected_at: string; severity: string };
    evaluation?: {
      evaluated_at: string;
      window: { start: string; end: string };
      impact: {
        user_error_rate: string | null;
        internal_error_rate: string | null;
        confirmed_services?: string[];
        potential_services?: string[];
        affected_pods?: string[];
        load_amplification?: string | null;
      };
    };
    dependencies?: [string, string, string][];
  };
  correlation?: {
    changes: Change[];
    signals: Signal[];
    gaps: string[];
    links: { left: string; right: string; basis: string }[];
    coverage: { source: string; status: string; count: number; start: string; end: string; retrieved_at: string; reason: string | null }[];
  };
  decision?: { candidates: Candidate[]; proposal: string | null; reason: string; review_question: string };
  reviews?: { version: number; action: string; actor: string; role: string; rationale: string; at: string; candidate_id: string | null }[];
}
