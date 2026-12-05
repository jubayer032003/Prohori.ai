export type IntegrationType = "nodejs" | "python" | "generic-otlp";

export type IntegrationConnectionStatus =
  | "waiting_for_telemetry"
  | "connected"
  | "partially_connected"
  | "stale"
  | "disabled";

export interface IntegrationSignalDetail {
  received: boolean;
  recent: boolean;
  last_seen_at: string | null;
  count: number;
}

export interface IntegrationApiKey {
  id: string;
  application_id: string;
  name: string;
  key_prefix: string;
  scope: string;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
  active: boolean;
}

export interface ConnectedApplication {
  id: string;
  name: string;
  service_name: string;
  canonical_service_id: string | null;
  expected_service_id: string;
  environment: string;
  integration_type: IntegrationType | string;
  slo_target: number;
  latency_threshold_ms: number;
  error_rate_alert_threshold: number;
  status: IntegrationConnectionStatus;
  metrics_received: boolean;
  logs_received: boolean;
  traces_received: boolean;
  signals: {
    metrics: IntegrationSignalDetail;
    logs: IntegrationSignalDetail;
    traces: IntegrationSignalDetail;
  };
  first_seen_at: string | null;
  last_seen_at: string | null;
  disabled_at: string | null;
  created_at: string;
  keys: IntegrationApiKey[];
}

export interface IntegrationSdkConfig {
  protocol: string;
  base_endpoint: string;
  signals: {
    metrics: string;
    logs: string;
    traces: string;
  };
  env: Record<string, string>;
  snippet: string;
}

export interface ConnectApplicationInput {
  name: string;
  service_name: string;
  environment: string;
  integration_type: IntegrationType;
}

export interface ConnectApplicationResponse {
  application: ConnectedApplication;
  api_key: IntegrationApiKey;
  secret: string;
  ingestion: IntegrationSdkConfig["signals"];
  sdk_config: IntegrationSdkConfig;
}

export interface IntegrationListResponse {
  items: ConnectedApplication[];
  ingestion_endpoint: string;
  signals: IntegrationSdkConfig["signals"];
}

export interface IntegrationDetailResponse {
  application: ConnectedApplication;
  ingestion: IntegrationSdkConfig["signals"];
  sdk_config: IntegrationSdkConfig;
}

export interface CreateIntegrationKeyResponse {
  api_key: IntegrationApiKey;
  secret: string;
}

export interface RegenerateIntegrationKeyResponse {
  revoked_key: IntegrationApiKey;
  api_key: IntegrationApiKey;
  secret: string;
}

export interface ObservedRecoveryResult {
  application_id: string;
  service_id: string | null;
  evaluation_id: string | null;
  evaluated_at: string | null;
  window_state: string;
  window_complete: boolean;
  eligible_requests: number;
  failed_requests: number;
  sli: number | null;
  error_rate: number | null;
  p95_ms: number | null;
  slo_target: number;
  error_rate_threshold: number;
  symptoms_recovered: boolean;
  manual_remediation_observed: boolean;
  verified_at: string;
  updated_incident_ids: string[];
}
