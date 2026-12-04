from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from prohori.adapters.persistence import Database
from prohori.adapters.persistence.agent import SqlAgentStore
from prohori.adapters.persistence.investigation import SqlInvestigationStore
from prohori.adapters.persistence.investigation_evidence import SqlInvestigationEvidence
from prohori.adapters.persistence.monitoring import LocalInbox, SqlMonitoringStore
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.adapters.reasoning.providers import FaultReasoning, OpenAIReasoning, RulesReasoning
from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.adapters.telemetry.observations import LokiObservationSource
from prohori.adapters.telemetry.ports import build_query_adapters
from prohori.application.agent.runtime import AgentRuntime
from prohori.application.agent.tools import InvestigationTools
from prohori.application.incident_commands import StartInvestigation
from prohori.application.investigation import (
    CorrelateInvestigation,
    InvestigateIncident,
    InvestigationBudget,
)
from prohori.application.monitoring import Monitor
from prohori.application.reliability import ReliabilityService
from prohori.application.reliability_observe import ObserveReliability
from prohori.application.replay import ReplayService
from prohori.config import Settings, get_settings
from prohori.domain.ports.contracts import IncidentCommand


@dataclass(slots=True)
class Container:
    settings: Settings
    database: Database
    telemetry: TelemetryGateway
    replay: ReplayService
    metrics_query: object
    log_query: object
    trace_query: object
    reliability: ReliabilityService
    observe_reliability: ObserveReliability
    monitoring: Monitor
    incident_command: IncidentCommand
    investigations: InvestigateIncident
    agent: AgentRuntime


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def build_container(
    settings: Settings | None = None, database: Database | None = None
) -> Container:
    resolved = settings or get_settings()
    resolved_database = database or Database(resolved.database_url)
    telemetry = TelemetryGateway(resolved)
    metrics_query, log_query, trace_query = build_query_adapters(resolved, telemetry)
    clock = SystemClock()
    reliability_store = SqlReliabilityStore(resolved_database)
    reliability = ReliabilityService(reliability_store, clock, resolved.slo)
    incident_command = StartInvestigation(reliability_store, clock)
    investigations = InvestigateIncident(
        SqlInvestigationStore(resolved_database),
        reliability_store,
        incident_command,
        CorrelateInvestigation(
            SqlInvestigationEvidence(
                resolved_database, telemetry, Path(resolved.fixture_root) / "changes"
            ),
            clock,
        ),
        clock,
        InvestigationBudget(
            resolved.investigation_services,
            resolved.investigation_records,
            resolved.investigation_history_hours,
            resolved.investigation_signal_minutes,
            resolved.investigation_seconds,
            resolved.investigation_candidates,
        ),
        resolved.investigation_auto_start,
    )
    monitoring = Monitor(
        SqlMonitoringStore(resolved_database),
        LokiObservationSource(telemetry),
        LocalInbox(resolved_database, clock),
        reliability,
        clock,
        resolved.slo_scheduled_services,
        timedelta(minutes=resolved.slo_schedule_minutes),
        timedelta(seconds=resolved.slo_lateness_seconds),
        resolved.slo_live_ingestion,
    )
    rules = RulesReasoning()
    reasoning = rules
    if resolved.reasoning_provider == "openai":
        reasoning = OpenAIReasoning(
            resolved.llm_model,
            resolved.llm_api_key.get_secret_value() if resolved.llm_api_key else "",
            resolved.runtime_limits.model_seconds,
        )
    elif resolved.reasoning_provider == "fault":
        if resolved.environment != "development":
            raise ValueError("Fault reasoning is available only in development")
        reasoning = FaultReasoning(
            Path(resolved.fixture_root) / "agentic" / "llm-faults.json",
            resolved.reasoning_fault_profile,
        )
    agent = AgentRuntime(
        SqlAgentStore(resolved_database),
        investigations,
        InvestigationTools(reliability_store),
        reasoning,
        rules if resolved.reasoning_fallback and reasoning is not rules else None,
        clock,
        resolved.runtime_limits,
        resolved.autonomy_level,
        tuple(resolved.agent_auto_severities),
    )
    return Container(
        settings=resolved,
        database=resolved_database,
        telemetry=telemetry,
        replay=ReplayService(resolved_database, resolved),
        metrics_query=metrics_query,
        log_query=log_query,
        trace_query=trace_query,
        reliability=reliability,
        observe_reliability=ObserveReliability(reliability),
        monitoring=monitoring,
        incident_command=incident_command,
        investigations=investigations,
        agent=agent,
    )
