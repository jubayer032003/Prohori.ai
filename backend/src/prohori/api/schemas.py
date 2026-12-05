from typing import Any

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    error: str
    message: str
    detail: str | None = None


class HealthResponse(BaseModel):
    status: str


class ReadinessResponse(BaseModel):
    ready: bool
    dependencies: dict[str, str]


class ServiceResponse(BaseModel):
    id: str
    name: str
    owning_team: str
    edge_path: bool
    critical_path: bool
    application_id: str | None = None
    logical_name: str | None = None
    environment: str | None = None


class SLOResponse(BaseModel):
    target: float
    error_budget_window_days: int
    exclusions: list[str]
    low_traffic_policy: dict[str, Any]
    burn_rate_tiers: list[dict[str, int | float]]
    corrected_specification: bool


class SystemStatusResponse(BaseModel):
    phase: int
    environment: str
    components: dict[str, str]
    service_count: int | None
