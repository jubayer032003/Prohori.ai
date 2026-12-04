export interface Service {
  id: string;
  name: string;
  owning_team: string;
  edge_path: boolean;
  critical_path: boolean;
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
