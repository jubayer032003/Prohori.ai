from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from prohori.domain.guardrails import AgentBudget
from prohori.domain.safety import SafetyPolicy
from prohori.domain.slo import BurnRateTier, LowTrafficPolicy, SLOConfiguration
from prohori.domain.value_objects import AutonomyLevel


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", env_prefix="PROHORI_", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql+asyncpg://prohori:prohori@localhost:5432/prohori"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    autonomy_level: AutonomyLevel = AutonomyLevel.L0_OBSERVE
    adapter_mode: str = "fixture"
    metrics_provider: str = "live"
    logs_provider: str = "live"
    traces_provider: str = "live"
    fixture_root: str = "/app/fixtures"
    otlp_http_endpoint: str = "http://localhost:4318"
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
    verification_hold_seconds: int = 300
    investigation_auto_start: bool = False
    investigation_services: int = Field(default=5, ge=1, le=8)
    investigation_records: int = Field(default=40, ge=3, le=100)
    investigation_history_hours: int = Field(default=24, ge=4, le=72)
    investigation_signal_minutes: int = Field(default=30, ge=5, le=60)
    investigation_seconds: int = Field(default=18, ge=5, le=45)
    investigation_candidates: int = Field(default=20, ge=2, le=40)
    investigation_demo_token: SecretStr | None = None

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
