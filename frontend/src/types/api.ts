export interface Service {
  id: string;
  name: string;
  owning_team: string;
  edge_path: boolean;
  critical_path: boolean;
  application_id?: string | null;
  logical_name?: string | null;
  environment?: string | null;
}

export interface SystemStatus {
  phase: number;
  environment: string;
  components: Record<string, string>;
  service_count: number | null;
}

export interface SloConfiguration {
  target: number;
  error_budget_window_days: number;
  exclusions: string[];
  burn_rate_tiers: Array<{
    tier: number;
    long_window_minutes: number;
    short_window_minutes: number;
    threshold: number;
  }>;
}

export interface TelemetryStatus {
  providers: Record<"metrics" | "logs" | "traces", string>;
  components: Record<string, { status: string; code?: number; error?: string }>;
  query_limit: number;
  fallback: string;
}

export interface TelemetryResult {
  source: string;
  query?: string;
  provenance?: string;
  retrieved_at?: string;
  items: unknown[];
  gaps: Array<{ source: string; reason: string; retryable: boolean }>;
}

export interface Scenario {
  id: string;
  title: string;
  description: string;
  provenance: string;
  signals?: string[];
  limitations: string[];
}

export interface ReplaySession {
  id: string;
  scenario_id: string;
  status: string;
  checkpoint: number;
  emitted_count: number;
  created_at: string;
  completed_at: string | null;
  last_error: string | null;
}

export interface OperationalTrace {
  trace_id: string;
  truncated: boolean;
  spans: Array<{
    service: string;
    instance: string;
    name: string;
    span_id: string;
    parent_span_id: string | null;
    start_unix_nano: string;
    duration_ns: number;
    status: string | number;
    outcome: string;
    attributes: Record<string, string | number | boolean>;
    links: Array<{ trace_id: string; span_id: string }>;
  }>;
}
