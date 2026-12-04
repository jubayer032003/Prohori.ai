export type ConnectionReadiness =
  | "waiting_for_telemetry"
  | "partially_connected"
  | "connected"
  | "stale"
  | "disabled";

export type ReasoningModeOption = "auto" | "groq" | "deterministic";

export type ProjectTelemetrySignal = "metrics" | "logs" | "traces";

export interface CustomerUser {
  id: string;
  email: string;
  display_name: string;
  disabled?: boolean;
  created_at?: string;
}

export interface CustomerWorkspace {
  id: string;
  name: string;
  slug: string;
  role?: string;
  owner_user_id?: string;
  created_at?: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  display_name: string;
  workspace_name?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface AuthSessionResponse {
  user: CustomerUser;
  workspace: CustomerWorkspace;
  csrf_token: string;
}

export interface AuthMeResponse {
  user: CustomerUser;
  workspaces: CustomerWorkspace[];
  csrf_token: string;
}

export interface LogoutResponse {
  ok: boolean;
}

export interface ProjectSummary {
  id: string;
  workspace_id: string;
  name: string;
  slug: string;
  default_environment: string;
  technology: string;
  slo_target: number;
  latency_threshold_ms: number;
  error_rate_alert_threshold?: number;
  created_at: string;
  readiness?: ConnectionReadiness;
  active_keys?: number;
  services_count?: number;
  open_incidents_count?: number;
}

export interface ProjectListResponse {
  items: ProjectSummary[];
}

export interface CreateProjectRequest {
  name: string;
  workspace_id?: string;
  default_environment?: string;
  technology?: string;
}

export interface MaskedApiKey {
  id: string;
  project_id: string;
  environment: string;
  name: string;
  key_prefix: string;
  scope: string;
  created_by?: string;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
}

export interface CreatedApiKeyPair {
  key: MaskedApiKey;
  secret: string;
}

export interface CreateProjectResponse {
  project: ProjectSummary;
  api_key?: CreatedApiKeyPair | null;
}

export interface ProjectLimits {
  max_compressed_bytes?: number;
  max_decompressed_bytes?: number;
  max_attributes_per_item?: number;
  max_attribute_value_chars?: number;
  max_requests_per_minute?: number;
  max_bytes_per_minute?: number;
  retention_days?: number;
  [key: string]: number | string | boolean | undefined;
}

export interface ProjectDetailResponse {
  project: ProjectSummary;
  limits: ProjectLimits;
}

export interface ProjectKeysListResponse {
  items: MaskedApiKey[];
}

export interface CreateKeyRequest {
  name: string;
  environment?: string;
}

export interface CreateKeyResponse {
  key: MaskedApiKey;
  secret: string;
}

export interface RevokeKeyResponse {
  key: MaskedApiKey;
}

export interface RotateKeyResponse {
  revoked_key: MaskedApiKey;
  key: MaskedApiKey;
  secret: string;
}

export interface SignalReadinessDetail {
  received: boolean;
  count?: number;
  last_received_at?: string | null;
}

export interface IntegrationStatusResponse {
  readiness: ConnectionReadiness;
  signals: {
    metrics: SignalReadinessDetail | boolean;
    logs: SignalReadinessDetail | boolean;
    traces: SignalReadinessDetail | boolean;
  };
  active_keys: number;
  otlp_endpoint: string;
  last_received_at: string | null;
}

export interface DiscoveredService {
  id: string;
  project_id: string;
  environment: string;
  service_name: string;
  logical_name?: string;
  canonical_service_id?: string;
  service_instance: string;
  service_version: string;
  signals_seen: {
    metrics?: boolean;
    logs?: boolean;
    traces?: boolean;
    [key: string]: boolean | number | string | undefined;
  };
  first_seen_at: string;
  last_seen_at: string;
  status?: string;
  request_count?: number;
  error_rate?: number | null;
  p95_latency_ms?: number | null;
}

export interface DiscoveredServicesResponse {
  items: DiscoveredService[];
}

export interface ReliabilityWindowSummary {
  minutes: number;
  start?: string;
  end?: string;
  total_requests: number;
  successful_requests?: number;
  failed_requests: number;
  availability: number | null;
  error_rate: number | null;
  burn_rate: number | null;
  error_budget_remaining?: number | null;
  error_budget_consumed?: number | null;
  allowed_errors?: number | null;
  state?: string;
  complete?: boolean;
  coverage_seconds?: number;
}

export interface ReliabilityLatencySummary {
  p50_ms: number | null;
  p95_ms: number | null;
  p99_ms: number | null;
  threshold_ms?: number;
  violated?: boolean | null;
  measured?: number;
}

export interface ReliabilitySeriesPoint {
  timestamp: string;
  requests: number;
  errors: number;
  availability?: number | null;
  error_rate?: number | null;
  p95_ms?: number | null;
}

export interface ProjectReliabilityEvaluation {
  id: string;
  service_id?: string;
  service_name?: string;
  evaluated_at: string;
  sli: number | null;
  burn_rate: number | null;
  state: string;
  policy_version?: string;
}

export interface ProjectReliabilityResponse {
  window: ReliabilityWindowSummary;
  latency: ReliabilityLatencySummary;
  slo_target: number;
  services: DiscoveredService[];
  evaluations: ProjectReliabilityEvaluation[];
  series: ReliabilitySeriesPoint[];
  incomplete_long_window_note: string | null;
}

export interface ProjectErrorGroup {
  id: string;
  project_id: string;
  environment: string;
  service_id: string;
  service_name: string;
  fingerprint: string;
  exception_type: string;
  message: string;
  route: string;
  release_version: string;
  stack_trace: string;
  occurrence_count: number;
  first_seen_at: string;
  last_seen_at: string;
  sample_trace_id: string | null;
  incident_id: string | null;
}

export interface ProjectErrorsResponse {
  items: ProjectErrorGroup[];
}

export interface ProjectTelemetryGap {
  source?: string;
  reason: string;
  retryable?: boolean;
}

export interface ProjectTelemetryResponse {
  signal: ProjectTelemetrySignal;
  items: Array<Record<string, unknown>>;
  gaps: Array<ProjectTelemetryGap | string>;
}

export interface ProjectIncident {
  id: string;
  project_id?: string;
  service: string;
  service_name?: string;
  severity: string;
  status: string;
  condition: string;
  attribution: string;
  detected_at: string;
  resolved_at?: string | null;
  route?: string | null;
  mode?: string;
  evaluation_id?: string | null;
}

export interface ProjectIncidentsResponse {
  items: ProjectIncident[];
}

export interface InvestigateIncidentRequest {
  reasoning_mode?: ReasoningModeOption;
}

export interface IncidentDiagnosis {
  summary: string;
  root_cause?: string;
  confidence?: string | number | null;
  supporting_evidence_ids?: string[];
  evidence_ids?: string[];
  access_uncertainty_notes?: string[];
  uncertainty_notes?: string[];
  mode?: string;
  telemetry_only?: boolean;
}

export interface IncidentRecommendation {
  title?: string;
  action?: string;
  description?: string;
  rationale?: string;
  risk?: string;
  priority?: string;
  evidence_ids?: string[];
}

export interface IncidentRecoveryHint {
  recovery_status?: string;
  telemetry_only?: boolean;
  can_verify?: boolean;
  reason?: string;
}

export interface InvestigateIncidentResponse {
  investigation: {
    id: string;
    incident_id: string;
    status: string;
    reasoning_mode?: string;
    created_at?: string;
    completed_at?: string | null;
    mode?: string;
    telemetry_only?: boolean;
  };
  session: Record<string, unknown> | null;
  diagnosis: IncidentDiagnosis | string;
  recommendations: Array<IncidentRecommendation | string>;
  recovery: IncidentRecoveryHint | null;
}

export interface VerifyRecoveryResponse {
  recovery_status: string;
  symptoms_recovered: boolean;
  cause_removal_verified: boolean;
  reason: string;
  post_fix_sli: number | string | null;
}
