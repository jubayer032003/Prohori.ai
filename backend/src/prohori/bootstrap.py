from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from prohori.adapters.persistence import Database
from prohori.adapters.persistence.monitoring import LocalInbox, SqlMonitoringStore
from prohori.adapters.persistence.reliability import SqlReliabilityStore
from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.adapters.telemetry.observations import LokiObservationSource
from prohori.adapters.telemetry.ports import build_query_adapters
from prohori.application.incident_commands import StartInvestigation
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
        incident_command=StartInvestigation(reliability_store, clock),
    )
