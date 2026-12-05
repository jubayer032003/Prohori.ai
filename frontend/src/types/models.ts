import type { Service } from "./api";

export type NumberText = string | null;

export interface WindowResult {
  state: string;
  eligible: number;
  failed: number;
  sli: NumberText;
  burn: NumberText;
  coverage_seconds: number;
  error_rate?: NumberText;
  successful?: number;
  minimum_requests?: number;
  coverage_gap_seconds?: number;
  start?: string;
  end?: string;
  gaps?: string[];
  complete?: boolean;
}

export interface Segment {
  id: string;
  eligible: number;
  failed: number;
  sli: NumberText;
  minimum_requests?: number;
}

export interface Evaluation {
  trace_id?: string;
  id: string;
  service: string;
  route: string | null;
  replay: string | null;
  evaluated_at: string;
  policy_version: string;
  incident_id?: string;
  objective: string;
  window: WindowResult;
  raw_sli: NumberText;
  tiers: Array<{
    tier: number;
    threshold: string;
    long: WindowResult;
    short: WindowResult;
    long_exceeds: boolean | null;
    short_exceeds: boolean | null;
    triggered: boolean | null;
  }>;
  exclusions: Array<{
    rule: string;
    explanation: string;
    observations: number;
    logical_requests: number;
    evidence_ids: string[];
    counterfactual: { sli: NumberText };
  }>;
  budget: {
    method: string;
    allowed: NumberText;
    remaining: NumberText;
    consumed: NumberText;
    observed_failures: number;
    window: WindowResult;
  };
  latency: {
    sli: NumberText;
    p50: NumberText;
    p95: NumberText;
    p99: NumberText;
    measured: number;
    missing: number;
    violated: boolean | null;
  };
  merchants: Segment[];
  routes: Segment[];
  unknown_merchant_requests: number;
  impact: {
    internal_error_rate: NumberText;
    user_error_rate: NumberText;
    load_amplification: NumberText;
    attempts_per_failed_request: NumberText;
    retry_attempts: number;
    canary_error_rate: NumberText;
    replicas?: Array<{
      id: string;
      attempts: number;
      failed_attempts: number;
      state: string;
      coverage_seconds: number;
    }>;
    affected_pods?: string[];
    confirmed_services?: string[];
    potential_services?: string[];
    confirmed_routes?: string[];
    confirmed_merchants?: string[];
    canary_share: NumberText;
    shedding_rate: NumberText;
  };
  detection: { condition: string; severity: string } | null;
  evidence_ids: string[];
}

export interface CounterEvaluation {
  tiers: Evaluation["tiers"];
  gaps: [string, string, string][];
  no_data_alert: boolean;
  evidence_ids: string[];
}

export interface Incident {
  id: string;
  severity: string;
  service: string;
  status?: string;
  condition: string;
  attribution: string;
  detected_at: string;
  route?: string | null;
  evaluation_id?: string | null;
  investigation_id?: string | null;
  evidence_count?: number;
  evidence_ids?: string[];
  impact?: Record<string, unknown>;
  updated_at?: string;
  application_id?: string | null;
  logical_service?: string | null;
  environment?: string | null;
  observed_recovery?: Record<string, unknown> | null;
}

export interface PlatformHealth {
  observed_at?: string;
  database: string;
  load_balancer: string;
  replicas: Record<string, string>;
  worker: { status: string; heartbeat_age_seconds: number | null };
  telemetry: Record<string, { status: string; code?: number }>;
  queue: Record<string, number | string | null> | null;
  reasoning: { provider: string; status: string; last_observed_at?: string | null };
  simulator: string;
  slo: {
    target: number;
    measured: number | null;
    coverage: number | null;
    eligible: number | null;
    history: string;
    burn: number | null;
    error_budget_remaining: number | null;
  };
  alerts:
    | {
        name: string;
        state: string;
        active_since: string | null;
        runbook: string | null;
        query?: string | null;
      }[]
    | null;
}

export interface AlertGroups {
  groups: {
    primary: string;
    dependency: string;
    status: string;
    members: { incident: string; service: string; evidence: string[] }[];
  }[];
  ungrouped: { incident: string; association: string }[];
  more: boolean;
}

export interface ServiceDependency {
  upstream_id: string;
  downstream_id: string;
  route: string;
  user_visible: boolean;
}

export interface ServiceTopology {
  services: Service[];
  dependencies: ServiceDependency[];
}

export interface AuditEvent {
  sequence: number;
  event_id: string;
  aggregate_id: string;
  aggregate_version: number;
  event_type: string;
  correlation_id: string;
  causation_id: string | null;
  occurred_at: string;
  payload: Record<string, unknown>;
}

export interface EvidenceSummary {
  id: string;
  type: string;
  source: string;
  locator: string;
  occurred_at: string;
  provenance: string;
  attributes: Record<string, unknown>;
}

export interface EvidenceDetail {
  id: string;
  source: string;
  locator: string;
  occurred_at: string;
  payload: Record<string, unknown>;
}

export interface MonitoringStatus {
  ingestion_enabled: boolean;
  scheduled_services: string[];
  interval_seconds: number;
  allowed_lateness_seconds: number;
  ingestion: {
    watermark: string;
    last_success: string | null;
    error: string | null;
    rejected: number;
  } | null;
  jobs: Array<{
    service_id: string;
    scheduled_at: string;
    status: string;
    attempts: number;
    evaluation_id: string | null;
    error: string | null;
  }>;
  notifications: Array<{
    id: string;
    incident_id: string;
    severity: string;
    condition: string;
    status: string;
    attempts: number;
    delivered_at: string | null;
    error: string | null;
  }>;
}

export interface SafetyPolicy {
  version: string;
  action: string;
  approval_required: boolean;
  execution_available: boolean;
  mandatory_order: string[];
}
