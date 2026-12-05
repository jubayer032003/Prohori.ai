"""PostgreSQL persistence store for connected application integrations."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.integration_models import (
    ApplicationApiKeyRow,
    ConnectedApplicationRow,
)
from prohori.adapters.persistence.models import (
    EventStoreRow,
    EvidenceRow,
    IncidentProjectionRow,
    IncidentRow,
    ObservationRow,
    ServiceRow,
)
from prohori.adapters.persistence.reliability_models import ReliabilityPolicyRow
from prohori.domain.integrations import (
    canonical_app_service_id,
    compute_integration_status,
    generate_ingestion_key,
    hash_ingestion_key,
)


def _masked_key(row: ApplicationApiKeyRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "application_id": row.application_id,
        "name": row.name,
        "key_prefix": row.key_prefix,
        "scope": row.scope,
        "created_at": row.created_at.isoformat(),
        "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
        "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
        "active": row.revoked_at is None,
    }


def _app_dict(
    row: ConnectedApplicationRow,
    keys: list[ApplicationApiKeyRow],
    now: datetime,
) -> dict[str, Any]:
    health = compute_integration_status(
        row.signals_seen,
        disabled=row.disabled_at is not None,
        now=now,
    )
    canonical_id = row.canonical_service_id or canonical_app_service_id(
        row.id, row.environment, row.service_name
    )
    return {
        "id": row.id,
        "name": row.name,
        "service_name": row.service_name,
        "canonical_service_id": row.canonical_service_id,
        "expected_service_id": canonical_id,
        "environment": row.environment,
        "integration_type": row.integration_type,
        "slo_target": float(row.slo_target),
        "latency_threshold_ms": int(row.latency_threshold_ms),
        "error_rate_alert_threshold": float(row.error_rate_alert_threshold),
        "status": health["status"],
        "metrics_received": health["metrics_received"],
        "logs_received": health["logs_received"],
        "traces_received": health["traces_received"],
        "signals": health["signals"],
        "first_seen_at": row.first_seen_at.isoformat() if row.first_seen_at else None,
        "last_seen_at": row.last_seen_at.isoformat() if row.last_seen_at else None,
        "disabled_at": row.disabled_at.isoformat() if row.disabled_at else None,
        "created_at": row.created_at.isoformat(),
        "keys": [_masked_key(item) for item in keys],
    }


class SqlIntegrationStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def create_application(
        self,
        *,
        name: str,
        service_name: str,
        environment: str,
        integration_type: str,
        slo_target: float,
        latency_threshold_ms: int,
        error_rate_alert_threshold: float,
        now: datetime,
    ) -> dict[str, Any]:
        app_id = f"app_{uuid4().hex[:16]}"
        key_id = f"key_{uuid4().hex[:16]}"
        raw_secret, key_prefix, key_hash = generate_ingestion_key()

        async with self.database.session() as session, session.begin():
            app_row = ConnectedApplicationRow(
                id=app_id,
                name=name.strip()[:120],
                service_name=service_name.strip()[:120],
                canonical_service_id=None,
                environment=environment.strip()[:40],
                integration_type=integration_type.strip()[:40],
                slo_target=slo_target,
                latency_threshold_ms=latency_threshold_ms,
                error_rate_alert_threshold=error_rate_alert_threshold,
                signals_seen={},
                first_seen_at=None,
                last_seen_at=None,
                disabled_at=None,
                created_at=now,
            )
            session.add(app_row)
            await session.flush()
            key_row = ApplicationApiKeyRow(
                id=key_id,
                application_id=app_id,
                name="Default ingestion key",
                key_prefix=key_prefix,
                key_hash=key_hash,
                scope="telemetry:ingest",
                created_at=now,
                last_used_at=None,
                revoked_at=None,
            )
            session.add(key_row)

        return {
            "application": _app_dict(app_row, [key_row], now),
            "api_key": _masked_key(key_row),
            "secret": raw_secret,
        }

    async def list_applications(self, now: datetime) -> list[dict[str, Any]]:
        async with self.database.session() as session:
            apps = (
                await session.scalars(
                    select(ConnectedApplicationRow).order_by(
                        ConnectedApplicationRow.created_at.desc()
                    )
                )
            ).all()
            keys = (
                await session.scalars(
                    select(ApplicationApiKeyRow).order_by(ApplicationApiKeyRow.created_at.desc())
                )
            ).all()
        by_app: dict[str, list[ApplicationApiKeyRow]] = {}
        for key in keys:
            by_app.setdefault(key.application_id, []).append(key)
        return [_app_dict(app, by_app.get(app.id, []), now) for app in apps]

    async def get_application(self, app_id: str, now: datetime) -> dict[str, Any] | None:
        async with self.database.session() as session:
            app = await session.get(ConnectedApplicationRow, app_id)
            if app is None:
                return None
            keys = (
                await session.scalars(
                    select(ApplicationApiKeyRow)
                    .where(ApplicationApiKeyRow.application_id == app_id)
                    .order_by(ApplicationApiKeyRow.created_at.desc())
                )
            ).all()
        return _app_dict(app, list(keys), now)

    async def create_key(self, app_id: str, name: str, now: datetime) -> dict[str, Any]:
        key_id = f"key_{uuid4().hex[:16]}"
        raw_secret, key_prefix, key_hash = generate_ingestion_key()
        async with self.database.session() as session, session.begin():
            app = await session.get(ConnectedApplicationRow, app_id, with_for_update=True)
            if app is None:
                raise LookupError("Unknown connected application")
            key_row = ApplicationApiKeyRow(
                id=key_id,
                application_id=app_id,
                name=name.strip()[:120] or "Ingestion key",
                key_prefix=key_prefix,
                key_hash=key_hash,
                scope="telemetry:ingest",
                created_at=now,
                last_used_at=None,
                revoked_at=None,
            )
            session.add(key_row)
        return {"api_key": _masked_key(key_row), "secret": raw_secret}

    async def revoke_key(self, app_id: str, key_id: str, now: datetime) -> dict[str, Any]:
        async with self.database.session() as session, session.begin():
            row = await session.scalar(
                select(ApplicationApiKeyRow)
                .where(
                    ApplicationApiKeyRow.id == key_id,
                    ApplicationApiKeyRow.application_id == app_id,
                )
                .with_for_update()
            )
            if row is None:
                raise LookupError("Unknown ingestion key")
            if row.revoked_at is None:
                row.revoked_at = now
        return _masked_key(row)

    async def regenerate_key(self, app_id: str, key_id: str, now: datetime) -> dict[str, Any]:
        new_id = f"key_{uuid4().hex[:16]}"
        raw_secret, key_prefix, key_hash = generate_ingestion_key()
        async with self.database.session() as session, session.begin():
            old_row = await session.scalar(
                select(ApplicationApiKeyRow)
                .where(
                    ApplicationApiKeyRow.id == key_id,
                    ApplicationApiKeyRow.application_id == app_id,
                )
                .with_for_update()
            )
            if old_row is None:
                raise LookupError("Unknown ingestion key")
            if old_row.revoked_at is None:
                old_row.revoked_at = now
            new_row = ApplicationApiKeyRow(
                id=new_id,
                application_id=app_id,
                name=old_row.name,
                key_prefix=key_prefix,
                key_hash=key_hash,
                scope=old_row.scope,
                created_at=now,
                last_used_at=None,
                revoked_at=None,
            )
            session.add(new_row)
        return {
            "revoked_key": _masked_key(old_row),
            "api_key": _masked_key(new_row),
            "secret": raw_secret,
        }

    async def set_disabled(self, app_id: str, *, disabled: bool, now: datetime) -> dict[str, Any]:
        async with self.database.session() as session, session.begin():
            app = await session.get(ConnectedApplicationRow, app_id, with_for_update=True)
            if app is None:
                raise LookupError("Unknown connected application")
            app.disabled_at = now if disabled else None
            keys = (
                await session.scalars(
                    select(ApplicationApiKeyRow)
                    .where(ApplicationApiKeyRow.application_id == app_id)
                    .order_by(ApplicationApiKeyRow.created_at.desc())
                )
            ).all()
        return _app_dict(app, list(keys), now)

    async def authenticate_ingestion_key(
        self, raw_key: str | None, now: datetime
    ) -> dict[str, Any] | None:
        if not raw_key or not raw_key.startswith("ph_live_"):
            return None
        digest = hash_ingestion_key(raw_key)
        async with self.database.session() as session, session.begin():
            pair = (
                await session.execute(
                    select(ApplicationApiKeyRow, ConnectedApplicationRow)
                    .join(
                        ConnectedApplicationRow,
                        ConnectedApplicationRow.id == ApplicationApiKeyRow.application_id,
                    )
                    .where(
                        ApplicationApiKeyRow.key_hash == digest,
                        ApplicationApiKeyRow.revoked_at.is_(None),
                        ConnectedApplicationRow.disabled_at.is_(None),
                    )
                )
            ).first()
            if pair is None:
                return None
            key_row, app_row = pair
            key_row.last_used_at = now
            return {
                "key_id": key_row.id,
                "application_id": app_row.id,
                "application_name": app_row.name,
                "service_name": app_row.service_name,
                "environment": app_row.environment,
                "slo_target": float(app_row.slo_target),
                "latency_threshold_ms": int(app_row.latency_threshold_ms),
                "error_rate_alert_threshold": float(app_row.error_rate_alert_threshold),
            }

    async def record_telemetry_ingestion(
        self,
        *,
        scope: dict[str, Any],
        signal: str,
        raw_service_name: str,
        canonical_service_id: str,
        now: datetime,
        metric_extractor: Callable[
            [dict[str, Any]], tuple[list[dict[str, Any]], dict[str, Any], int]
        ]
        | None = None,
        record_count: int = 0,
    ) -> None:
        """Discover/update the service catalog entry and persist metric observations."""
        async with self.database.session() as session, session.begin():
            app = await session.get(
                ConnectedApplicationRow, scope["application_id"], with_for_update=True
            )
            if app is None or app.disabled_at is not None:
                return

            display_name = f"{app.name} ({raw_service_name})"[:200]
            svc_stmt = insert(ServiceRow).values(
                id=canonical_service_id,
                name=display_name,
                owning_team=f"APP:{app.name}"[:100],
                edge_path=True,
                critical_path=True,
                created_at=now,
                application_id=app.id,
                environment=app.environment,
                logical_name=raw_service_name[:120],
            )
            await session.execute(
                svc_stmt.on_conflict_do_update(
                    index_elements=[ServiceRow.id],
                    set_={
                        "name": svc_stmt.excluded.name,
                        "logical_name": svc_stmt.excluded.logical_name,
                        "environment": svc_stmt.excluded.environment,
                    },
                )
            )
            await session.execute(
                insert(ReliabilityPolicyRow)
                .values(
                    service_id=canonical_service_id,
                    options={
                        "minutes": 1,
                        "minimum": 5,
                        "target": float(app.slo_target),
                        "latency_ms": str(int(app.latency_threshold_ms)),
                        "latency_target": "0.95",
                        "short_window_error_rate_threshold": float(app.error_rate_alert_threshold),
                    },
                )
                .on_conflict_do_nothing(index_elements=[ReliabilityPolicyRow.service_id])
            )

            seen = deepcopy(app.signals_seen or {})
            added_records = record_count
            if metric_extractor is not None:
                cursors = dict(seen.get("metric_cursors") or {})
                observations, next_cursors, extracted_count = metric_extractor(cursors)
                seen["metric_cursors"] = next_cursors
                added_records = max(added_records, extracted_count)
                for obs in observations:
                    obs_stmt = (
                        insert(ObservationRow)
                        .values(
                            id=obs["id"],
                            service_id=canonical_service_id,
                            observation_type=obs["observation_type"],
                            observed_at=obs["observed_at"],
                            window_start=obs["window_start"],
                            window_end=obs["window_end"],
                            deduplication_key=obs["deduplication_key"],
                            payload=obs["payload"],
                        )
                        .on_conflict_do_nothing(index_elements=[ObservationRow.deduplication_key])
                        .returning(ObservationRow.id)
                    )
                    inserted_obs_id = await session.scalar(obs_stmt)
                    if inserted_obs_id is not None:
                        await session.execute(
                            insert(EvidenceRow)
                            .values(
                                id=obs["evidence_id"],
                                observation_id=inserted_obs_id,
                                evidence_type="metric",
                                source="connected-app-otlp",
                                locator=obs["locator"],
                                payload=obs["evidence_payload"],
                                occurred_at=obs["observed_at"],
                            )
                            .on_conflict_do_nothing(index_elements=[EvidenceRow.id])
                        )

            prev_signal = seen.get(signal) if isinstance(seen.get(signal), dict) else {}
            prev_count = int(prev_signal.get("count", 0))
            seen[signal] = {
                "first_seen_at": prev_signal.get("first_seen_at") or now.isoformat(),
                "last_seen_at": now.isoformat(),
                "count": prev_count + max(1, added_records),
            }
            app.signals_seen = seen
            if app.canonical_service_id is None:
                app.canonical_service_id = canonical_service_id
            if app.first_seen_at is None:
                app.first_seen_at = now
            app.last_seen_at = now

    async def active_connected_services(self) -> list[str]:
        async with self.database.session() as session:
            rows = (
                await session.scalars(
                    select(ConnectedApplicationRow.canonical_service_id).where(
                        ConnectedApplicationRow.disabled_at.is_(None),
                        ConnectedApplicationRow.canonical_service_id.is_not(None),
                    )
                )
            ).all()
        return [row for row in rows if row]

    async def assess_recovery(
        self,
        *,
        app_id: str,
        evaluation: dict[str, Any],
        now: datetime,
    ) -> dict[str, Any]:
        """Record observed recovery assessment for a connected application."""
        async with self.database.session() as session, session.begin():
            app = await session.get(ConnectedApplicationRow, app_id)
            if app is None:
                raise LookupError("Unknown connected application")
            win = evaluation.get("window") or {}
            lat = evaluation.get("latency") or {}
            eligible = int(win.get("eligible") or 0)
            failed = int(win.get("failed") or 0)
            sli = float(win["sli"]) if win.get("sli") is not None else None
            error_rate = float(win["error_rate"]) if win.get("error_rate") is not None else None
            p95_ms = float(lat["p95"]) if lat.get("p95") is not None else None
            window_complete = bool(win.get("complete"))
            window_state = str(win.get("state") or "unknown")
            error_threshold = float(app.error_rate_alert_threshold)
            symptoms_recovered = (
                window_complete
                and window_state == "valid"
                and eligible >= 5
                and error_rate is not None
                and error_rate < error_threshold
                and not lat.get("violated")
            )
            assessment = {
                "application_id": app.id,
                "service_id": evaluation.get("service"),
                "evaluation_id": evaluation.get("id"),
                "evaluated_at": evaluation.get("evaluated_at"),
                "window_state": window_state,
                "window_complete": window_complete,
                "eligible_requests": eligible,
                "failed_requests": failed,
                "sli": sli,
                "error_rate": error_rate,
                "p95_ms": p95_ms,
                "slo_target": float(app.slo_target),
                "error_rate_threshold": error_threshold,
                "symptoms_recovered": symptoms_recovered,
                "manual_remediation_observed": symptoms_recovered,
                "verified_at": now.isoformat(),
            }
            active = (
                await session.execute(
                    select(IncidentRow, IncidentProjectionRow)
                    .join(
                        IncidentProjectionRow, IncidentProjectionRow.incident_id == IncidentRow.id
                    )
                    .where(
                        IncidentRow.application_id == app_id,
                        IncidentRow.status != "RESOLVED",
                    )
                    .with_for_update(of=IncidentRow)
                )
            ).all()
            updated_incidents: list[str] = []
            for inc, proj in active:
                inc.updated_at = now
                inc.aggregate_version += 1
                proj.projection_version = inc.aggregate_version
                proj.updated_at = now
                proj.data = dict(proj.data) | {
                    "observed_recovery": assessment,
                }
                session.add(
                    EventStoreRow(
                        event_id=f"{inc.id}:{inc.aggregate_version}",
                        aggregate_id=inc.id,
                        aggregate_version=inc.aggregate_version,
                        event_type="application_recovery_observed",
                        correlation_id=evaluation.get("id") or inc.id,
                        causation_id=None,
                        occurred_at=now,
                        payload=assessment,
                    )
                )
                updated_incidents.append(inc.id)
        return assessment | {"updated_incident_ids": updated_incidents}


def decimal_str(value: float | Decimal) -> str:
    return str(value)
