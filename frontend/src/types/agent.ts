export type Autonomy = "L0" | "L1" | "L2" | "L3";

export interface AgentControl {
  version: number;
  autonomy: Autonomy;
  stopped: boolean;
  effective_autonomy: Autonomy;
  actor: string | null;
  changed_at: string | null;
}

interface Provider {
  provider: string;
  model: string | null;
  status: string;
}

export interface AgentStatus {
  controls: AgentControl;
  providers: { primary: Provider; last_observed: { status: string; at: string } | null; fallback: Provider | null };
  automatic_severities: string[];
}

export interface AgentSession {
  id: string;
  incident_id: string;
  investigation_id: string;
  state: string;
  version: number;
  created_at: string;
  deadline: string | null;
  autonomy: Autonomy;
  reason: string | null;
  using_fallback: boolean;
  limits: Record<string, number>;
  usage: Record<string, number>;
  checkpoint: {
    id: string;
    status: string;
    role: string;
    expires_at: string;
    proposal: { kind: string; question?: string; validated?: { candidate_id: string; mechanism: string; target?: string; evidence_ids: string[] } };
    response?: { actor: string; rationale: string; decision: string; at: string };
  } | null;
}

export interface AgentEvent {
  kind: string;
  version: number;
  at: string;
  step?: number;
  provider?: string;
  provider_status?: string;
  model?: string;
  input_tokens?: number | null;
  output_tokens?: number | null;
  tool?: string;
  reason?: string;
  rejected?: boolean;
  outcome?: string;
  duration_ms?: number;
  evidence_ids?: string[];
  suspicious_evidence?: boolean;
  arguments?: Record<string, unknown>;
  result?: Record<string, unknown>;
}

export interface AgentTool {
  name: string;
  purpose: string;
  side_effect: string;
  minimum_autonomy: Autonomy;
  timeout_seconds: number;
  permitted: boolean;
}
