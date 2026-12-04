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
  host?: string | null;
  reasoning_effort?: string | null;
  status: string;
}

export interface RateLimitWindow {
  used: number;
  limit: number;
}

export interface ProviderRateLimit {
  rpm: RateLimitWindow;
  rpd: RateLimitWindow;
  tpm: RateLimitWindow;
  tpd: RateLimitWindow;
  throttled: boolean;
  blocked_until: string | null;
  block_reason: string | null;
  provider_headers: Record<string, number | string> | null;
}

export interface AgentStatus {
  controls: AgentControl;
  providers: {
    primary: Provider;
    last_observed: {
      status: string;
      at: string;
      model?: string | null;
      input_tokens?: number | null;
      output_tokens?: number | null;
      reasoning_tokens?: number | null;
    } | null;
    fallback: Provider | null;
    rate_limit?: ProviderRateLimit | null;
  };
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
  provider?: string | null;
  model?: string | null;
  next_run_at?: string | null;
  limits: Record<string, number>;
  usage: Record<string, number>;
  checkpoint: {
    id: string;
    status: string;
    role: string;
    expires_at: string;
    proposal: {
      kind: string;
      question?: string;
      validated?: { candidate_id: string; mechanism: string; target?: string; evidence_ids: string[] };
    };
    response?: { actor: string; rationale: string; decision: string; at: string };
  } | null;
}

export interface AgentEvent {
  trace_id?: string;
  kind: string;
  version: number;
  at: string;
  step?: number;
  provider?: string;
  provider_status?: string;
  model?: string | null;
  input_tokens?: number | null;
  output_tokens?: number | null;
  reasoning_tokens?: number | null;
  total_tokens?: number | null;
  estimated_input_tokens?: number | null;
  reserved_output_tokens?: number | null;
  request_bytes?: number | null;
  throttled?: boolean;
  retry_after_seconds?: number | null;
  fallback?: boolean;
  call_id?: string | null;
  tool?: string;
  reason?: string;
  rejected?: boolean;
  outcome?: string;
  duration_ms?: number;
  model_ms?: number;
  tool_ms?: number;
  evidence_ids?: string[];
  suspicious_evidence?: boolean;
  context_truncated?: boolean;
  compaction?: {
    total_results: number;
    included_results: number;
    omitted_results: number;
    truncated: boolean;
    request_bytes: number;
    estimated_input_tokens: number;
  } | null;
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
