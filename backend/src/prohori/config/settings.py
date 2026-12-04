from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from prohori.domain.agent import AgentLimits
from prohori.domain.guardrails import AgentBudget
from prohori.domain.safety import SafetyPolicy
from prohori.domain.slo import BurnRateTier, LowTrafficPolicy, SLOConfiguration
from prohori.domain.value_objects import AutonomyLevel


class AgentLimitSettings(BaseModel):
    steps: int = Field(default=12, ge=1, le=40)
    model_calls: int = Field(default=12, ge=1, le=40)
    tool_calls: int = Field(default=12, ge=1, le=40)
    per_tool: int = Field(default=3, ge=1, le=8)
    duplicates: int = Field(default=1, ge=1, le=3)
    errors: int = Field(default=4, ge=1, le=12)
    seconds: int = Field(default=180, ge=10, le=600)
    model_seconds: int = Field(default=20, ge=1, le=60)
    tool_seconds: int = Field(default=4, ge=1, le=15)
    context_bytes: int = Field(default=22_000, ge=8_000, le=48_000)
    input_units: int = Field(default=230_000, ge=8_000, le=1_000_000)
    output_tokens: int = Field(default=600, ge=32, le=2000)
    output_total: int = Field(default=9600, ge=32, le=80_000)
    result_limit: int = Field(default=12, ge=3, le=25)
    concurrent: int = Field(default=1, ge=1, le=4)
    review_seconds: int = Field(default=900, ge=10, le=86_400)
    context_tokens: int = Field(default=5_000, ge=500, le=32_000)
    total_tokens: int = Field(default=12_000, ge=500, le=200_000)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file="../.env", env_prefix="PROHORI_", extra="ignore", populate_by_name=True
    )

    environment: str = "development"
    demo_profile: bool = False
    instance_id: str = Field(default="api-local", pattern=r"^[a-zA-Z0-9_-]{1,40}$")
    strict_readiness: bool = False
    platform_ha: bool = False
    trace_acceptance: bool = False
    simulator_faults_enabled: bool = False
    platform_slo_target: float = Field(default=0.999, gt=0, lt=1)
    database_url: str = "postgresql+asyncpg://prohori:prohori@localhost:5432/prohori"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    autonomy_level: AutonomyLevel = AutonomyLevel.L0_OBSERVE
    adapter_mode: str = "fixture"
    metrics_provider: str = "live"
    logs_provider: str = "live"
    traces_provider: str = "live"
    fixture_root: str = "/app/fixtures"
    otlp_http_endpoint: str = "http://localhost:4318"
    public_ingestion_url: str = "http://localhost:8000"
    customer_default_slo_target: float = Field(default=0.999, gt=0, lt=1)
    customer_default_latency_threshold_ms: int = Field(default=500, ge=1, le=120_000)
    customer_default_error_rate_alert_threshold: float = Field(default=0.05, gt=0, le=1)
    customer_max_projects_per_workspace: int = Field(default=10, ge=1, le=1_000)
    customer_max_keys_per_project: int = Field(default=10, ge=1, le=1_000)
    customer_max_services_per_project: int = Field(default=25, ge=1, le=10_000)
    customer_ingest_rpm: int = Field(default=1_200, ge=1, le=1_000_000)
    customer_ingest_daily_requests: int = Field(default=250_000, ge=1, le=100_000_000)
    customer_ingest_daily_bytes: int = Field(
        default=64 * 1024 * 1024, ge=1_024, le=10 * 1024 * 1024 * 1024
    )
    prometheus_url: str = "http://localhost:9090"
    loki_url: str = "http://localhost:3100"
    tempo_url: str = "http://localhost:3200"
    telemetry_timeout_seconds: float = 3.0
    telemetry_query_limit: int = 200
    replay_poll_seconds: float = 1.0
    slo_scheduled_services: list[str] = Field(default_factory=list, max_length=8)
    slo_schedule_minutes: int = Field(default=1, ge=1, le=60)
    slo_live_ingestion: bool = False
    slo_lateness_seconds: int = Field(default=15, ge=5, le=60)
    slo_target: float = 0.999
    error_budget_window_days: int = 30
    low_traffic_minimum_requests: int = 100
    human_change_recency_minutes: int = 30
    notification_webhook_url: str = ""
    notification_allowed_hosts: list[str] = Field(default_factory=list, max_length=16)
    safety_snapshot_seconds: int = Field(default=120, ge=10, le=600)
    safety_approval_seconds: int = Field(default=900, ge=30, le=3600)
    safety_enable_simulated_state: bool = False
    remediation_simulator_enabled: bool = False
    verification_hold_seconds: int = Field(default=300, ge=60, le=3600)
    investigation_auto_start: bool = False
    investigation_services: int = Field(default=5, ge=1, le=8)
    investigation_records: int = Field(default=40, ge=3, le=100)
    investigation_history_hours: int = Field(default=24, ge=4, le=72)
    investigation_signal_minutes: int = Field(default=30, ge=5, le=60)
    investigation_seconds: int = Field(default=18, ge=5, le=45)
    investigation_candidates: int = Field(default=20, ge=2, le=40)
    investigation_demo_token: SecretStr | None = None
    reasoning_provider: Literal["rules", "openai", "groq", "fault"] = Field(
        default="rules",
        validation_alias=AliasChoices("PROHORI_REASONING_PROVIDER", "REASONING_PROVIDER"),
    )
    reasoning_fallback: bool = True
    llm_fallback_provider: Literal["rules", "none"] = Field(
        default="rules",
        validation_alias=AliasChoices("PROHORI_LLM_FALLBACK_PROVIDER", "LLM_FALLBACK_PROVIDER"),
    )
    reasoning_fault_profile: str = Field(default="mixed", pattern=r"^[a-z-]{1,40}$")
    llm_base_url: str = Field(
        default="",
        validation_alias=AliasChoices("PROHORI_LLM_BASE_URL", "LLM_BASE_URL"),
    )
    llm_model: str = Field(
        default="",
        pattern=r"^[a-zA-Z0-9_.:/-]{0,120}$",
        validation_alias=AliasChoices("PROHORI_LLM_MODEL", "LLM_MODEL"),
    )
    groq_fallback_model: str = Field(
        default="",
        pattern=r"^[a-zA-Z0-9_.:/-]{0,120}$",
        validation_alias=AliasChoices("PROHORI_GROQ_FALLBACK_MODEL", "GROQ_FALLBACK_MODEL"),
    )
    llm_reasoning_effort: Literal["low", "medium", "high"] = Field(
        default="low",
        validation_alias=AliasChoices("PROHORI_LLM_REASONING_EFFORT", "LLM_REASONING_EFFORT"),
    )
    llm_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("PROHORI_LLM_API_KEY", "OPENAI_API_KEY")
    )
    groq_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("PROHORI_GROQ_API_KEY", "GROQ_API_KEY")
    )
    groq_rpm: int = Field(default=30, ge=1, le=10_000)
    groq_rpd: int = Field(default=1_000, ge=1, le=1_000_000)
    groq_tpm: int = Field(default=8_000, ge=500, le=10_000_000)
    groq_tpd: int = Field(default=200_000, ge=1_000, le=100_000_000)
    agent_auto_severities: list[Literal["SEV-1", "SEV-2", "SEV-3"]] = Field(
        default_factory=list, max_length=3
    )
    agent_max_steps: int | None = Field(
        default=None,
        ge=1,
        le=40,
        validation_alias=AliasChoices("PROHORI_AGENT_MAX_STEPS", "AGENT_MAX_STEPS"),
    )
    agent_max_model_calls: int | None = Field(
        default=None,
        ge=1,
        le=40,
        validation_alias=AliasChoices("PROHORI_AGENT_MAX_MODEL_CALLS", "AGENT_MAX_MODEL_CALLS"),
    )
    agent_max_tool_calls: int | None = Field(
        default=None,
        ge=1,
        le=40,
        validation_alias=AliasChoices("PROHORI_AGENT_MAX_TOOL_CALLS", "AGENT_MAX_TOOL_CALLS"),
    )
    agent_max_context_tokens: int | None = Field(
        default=None,
        ge=500,
        le=32_000,
        validation_alias=AliasChoices(
            "PROHORI_AGENT_MAX_CONTEXT_TOKENS", "AGENT_MAX_CONTEXT_TOKENS"
        ),
    )
    agent_max_completion_tokens: int | None = Field(
        default=None,
        ge=32,
        le=2_000,
        validation_alias=AliasChoices(
            "PROHORI_AGENT_MAX_COMPLETION_TOKENS", "AGENT_MAX_COMPLETION_TOKENS"
        ),
    )
    agent_max_total_tokens: int | None = Field(
        default=None,
        ge=500,
        le=200_000,
        validation_alias=AliasChoices("PROHORI_AGENT_MAX_TOTAL_TOKENS", "AGENT_MAX_TOTAL_TOKENS"),
    )
    agent_max_concurrent_sessions: int | None = Field(
        default=None,
        ge=1,
        le=4,
        validation_alias=AliasChoices(
            "PROHORI_AGENT_MAX_CONCURRENT_SESSIONS", "AGENT_MAX_CONCURRENT_SESSIONS"
        ),
    )
    agent_limits: AgentLimitSettings = Field(default_factory=AgentLimitSettings)

    @property
    def runtime_limits(self) -> AgentLimits:
        values = self.agent_limits.model_dump()
        overrides = {
            "steps": self.agent_max_steps,
            "model_calls": self.agent_max_model_calls,
            "tool_calls": self.agent_max_tool_calls,
            "context_tokens": self.agent_max_context_tokens,
            "output_tokens": self.agent_max_completion_tokens,
            "total_tokens": self.agent_max_total_tokens,
            "concurrent": self.agent_max_concurrent_sessions,
        }
        for key, value in overrides.items():
            if value is not None:
                values[key] = value
        return AgentLimits(**values)

    @property
    def fallback_enabled(self) -> bool:
        return self.reasoning_fallback and self.llm_fallback_provider == "rules"

    @property
    def slo(self) -> SLOConfiguration:
        return SLOConfiguration(
            target=self.slo_target,
            error_budget_window_days=self.error_budget_window_days,
            tiers=(
                BurnRateTier(1, 60, 5, 14.4),
                BurnRateTier(2, 360, 30, 6.0),
                BurnRateTier(3, 1_440, 120, 3.0),
                BurnRateTier(4, 4_320, 360, 1.0),
            ),
            exclusions=("active_canary_route", "local_rate_limit", "retry_deduplication"),
            low_traffic=LowTrafficPolicy(
                minimum_requests=self.low_traffic_minimum_requests, no_data_is_alert=True
            ),
        )

    @property
    def safety(self) -> SafetyPolicy:
        return SafetyPolicy(
            default_autonomy=self.autonomy_level,
            human_change_recency_minutes=self.human_change_recency_minutes,
            verification_hold_seconds=self.verification_hold_seconds,
        )

    @property
    def agent_budget(self) -> AgentBudget:
        return AgentBudget()


@lru_cache
def get_settings() -> Settings:
    return Settings()
