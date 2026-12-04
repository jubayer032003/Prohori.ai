"""PostgreSQL store for Phase 12 customer auth, workspaces, projects, keys, services & errors."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from typing import Any
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert

from prohori.adapters.persistence.customer_models import (
    AuthRateLimitRow,
    ProjectApiKeyRow,
    ProjectErrorRow,
    ProjectRow,
    ProjectServiceRow,
    ProjectUsageCounterRow,
    UserRow,
    UserSessionRow,
    WorkspaceMemberRow,
    WorkspaceRow,
)
from prohori.adapters.persistence.database import Database
from prohori.adapters.persistence.models import (
    EventStoreRow,
    EvidenceRow,
    IncidentProjectionRow,
    IncidentRow,
    ObservationRow,
    ServiceRow,
)
from prohori.domain.customer import (
    canonical_service_id,
    compute_connection_readiness,
    error_fingerprint,
    sanitize_telemetry_attributes,
    sanitize_text_message,
    slugify,
)
from prohori.domain.slo.evaluator import Attempt, Coverage, Evaluator
from prohori.domain.slo.policy import BurnRateTier, LowTrafficPolicy, SLOConfiguration

_HASHER = PasswordHasher()

MAX_PROJECTS_PER_WORKSPACE = 10
MAX_KEYS_PER_PROJECT = 10
MAX_SERVICES_PER_PROJECT = 25
INGEST_RPM_LIMIT = 1_200
INGEST_DAILY_REQ_LIMIT = 250_000
INGEST_DAILY_BYTES_LIMIT = 64 * 1024 * 1024  # 64 MiB/day development free tier


def _digest(secret: str) -> str:
    return sha256(secret.encode("utf-8")).hexdigest()


def _user_dict(row: UserRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "email": row.email,
        "display_name": row.display_name,
        "created_at": row.created_at.isoformat(),
    }


def _project_dict(row: ProjectRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "workspace_id": row.workspace_id,
        "name": row.name,
        "slug": row.slug,
        "default_environment": row.default_environment,
        "technology": row.technology,
        "slo_target": float(row.slo_target),
        "latency_threshold_ms": int(row.latency_threshold_ms),
        "error_rate_alert_threshold": float(row.error_rate_alert_threshold),
        "created_at": row.created_at.isoformat(),
    }


def _masked_key_dict(row: ProjectApiKeyRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "project_id": row.project_id,
        "environment": row.environment,
        "name": row.name,
        "key_prefix": row.key_prefix,
        "scope": row.scope,
        "created_at": row.created_at.isoformat(),
        "last_used_at": row.last_used_at.isoformat() if row.last_used_at else None,
        "revoked_at": row.revoked_at.isoformat() if row.revoked_at else None,
        "active": row.revoked_at is None,
    }


class AuthError(ValueError):
    """Domain/security error during authentication or rate-limiting."""

    def __init__(self, message: str, *, status_code: int = 401) -> None:
        super().__init__(message)
        self.status_code = status_code


class QuotaError(ValueError):
    """Free-tier quota or rate-limit rejection."""

    def __init__(self, message: str, *, status_code: int = 429) -> None:
        super().__init__(message)
        self.status_code = status_code


class SqlCustomerStore:
    def __init__(
        self,
        database: Database,
        *,
        max_projects_per_workspace: int = MAX_PROJECTS_PER_WORKSPACE,
        max_keys_per_project: int = MAX_KEYS_PER_PROJECT,
        max_services_per_project: int = MAX_SERVICES_PER_PROJECT,
        ingest_rpm_limit: int = INGEST_RPM_LIMIT,
        ingest_daily_request_limit: int = INGEST_DAILY_REQ_LIMIT,
        ingest_daily_bytes_limit: int = INGEST_DAILY_BYTES_LIMIT,
    ) -> None:
        self.database = database
        self.max_projects_per_workspace = max_projects_per_workspace
        self.max_keys_per_project = max_keys_per_project
        self.max_services_per_project = max_services_per_project
        self.ingest_rpm_limit = ingest_rpm_limit
        self.ingest_daily_request_limit = ingest_daily_request_limit
        self.ingest_daily_bytes_limit = ingest_daily_bytes_limit

    async def _check_auth_rate(self, bucket: str, now: datetime, limit: int = 25) -> None:
        async with self.database.session() as session, session.begin():
            row = await session.get(AuthRateLimitRow, bucket, with_for_update=True)
            window = timedelta(minutes=5)
            if row is None:
                session.add(AuthRateLimitRow(bucket_key=bucket, attempts=1, window_started_at=now))
                return
            if now - row.window_started_at > window:
                row.attempts = 1
                row.window_started_at = now
                return
            if row.attempts >= limit:
                raise AuthError(
                    "Too many authentication attempts; try again shortly", status_code=429
                )
            row.attempts += 1

    async def register(
        self,
        *,
        email: str,
        password: str,
        display_name: str,
        workspace_name: str | None,
        now: datetime,
    ) -> dict[str, Any]:
        norm_email = email.strip().lower()
        await self._check_auth_rate(f"reg:{norm_email[:120]}", now, limit=15)
        if len(password) < 8:
            raise AuthError("Password must be at least 8 characters", status_code=422)
        pw_hash = _HASHER.hash(password)
        user_id = f"usr_{uuid4().hex[:20]}"
        ws_name = (
            workspace_name or f"{display_name.strip() or norm_email.split('@')[0]} Workspace"
        ).strip()
        ws_id = f"ws_{uuid4().hex[:20]}"
        ws_slug = f"{slugify(ws_name, 'workspace')}-{uuid4().hex[:6]}"
        session_secret = secrets.token_urlsafe(32)
        csrf_token = secrets.token_urlsafe(24)
        session_id = f"sess_{uuid4().hex[:20]}"

        async with self.database.session() as session, session.begin():
            existing = await session.scalar(select(UserRow).where(UserRow.email == norm_email))
            if existing is not None:
                raise AuthError("An account with this email already exists", status_code=409)
            user_row = UserRow(
                id=user_id,
                email=norm_email,
                display_name=display_name.strip()[:120] or norm_email,
                password_hash=pw_hash,
                disabled=False,
                created_at=now,
            )
            ws_row = WorkspaceRow(
                id=ws_id,
                name=ws_name[:120],
                slug=ws_slug,
                owner_user_id=user_id,
                created_at=now,
            )
            member_row = WorkspaceMemberRow(
                workspace_id=ws_id,
                user_id=user_id,
                role="owner",
                created_at=now,
            )
            sess_row = UserSessionRow(
                id=session_id,
                user_id=user_id,
                token_hash=_digest(session_secret),
                csrf_token=csrf_token,
                created_at=now,
                expires_at=now + timedelta(days=7),
                revoked_at=None,
            )
            session.add_all([user_row, ws_row, member_row, sess_row])

        return {
            "user": _user_dict(user_row),
            "workspace": {
                "id": ws_row.id,
                "name": ws_row.name,
                "slug": ws_row.slug,
                "role": "owner",
            },
            "workspaces": [
                {"id": ws_row.id, "name": ws_row.name, "slug": ws_row.slug, "role": "owner"}
            ],
            "session_token": session_secret,
            "csrf_token": csrf_token,
        }

    async def login(self, *, email: str, password: str, now: datetime) -> dict[str, Any]:
        norm_email = email.strip().lower()
        await self._check_auth_rate(f"login:{norm_email[:120]}", now, limit=25)
        session_secret = secrets.token_urlsafe(32)
        csrf_token = secrets.token_urlsafe(24)
        session_id = f"sess_{uuid4().hex[:20]}"

        async with self.database.session() as session, session.begin():
            user = await session.scalar(select(UserRow).where(UserRow.email == norm_email))
            if user is None or user.disabled:
                raise AuthError("Invalid email or password", status_code=401)
            try:
                _HASHER.verify(user.password_hash, password)
            except (VerifyMismatchError, InvalidHashError) as exc:
                raise AuthError("Invalid email or password", status_code=401) from exc
            sess_row = UserSessionRow(
                id=session_id,
                user_id=user.id,
                token_hash=_digest(session_secret),
                csrf_token=csrf_token,
                created_at=now,
                expires_at=now + timedelta(days=7),
                revoked_at=None,
            )
            session.add(sess_row)
            ws_rows = (
                await session.execute(
                    select(WorkspaceRow, WorkspaceMemberRow.role)
                    .join(WorkspaceMemberRow, WorkspaceMemberRow.workspace_id == WorkspaceRow.id)
                    .where(WorkspaceMemberRow.user_id == user.id)
                    .order_by(WorkspaceRow.created_at)
                )
            ).all()

        workspaces = [
            {"id": ws.id, "name": ws.name, "slug": ws.slug, "role": role} for ws, role in ws_rows
        ]
        return {
            "user": _user_dict(user),
            "workspace": workspaces[0] if workspaces else None,
            "workspaces": workspaces,
            "session_token": session_secret,
            "csrf_token": csrf_token,
        }

    async def get_session(self, session_token: str | None, now: datetime) -> dict[str, Any] | None:
        if not session_token:
            return None
        th = _digest(session_token)
        async with self.database.session() as session:
            pair = (
                await session.execute(
                    select(UserSessionRow, UserRow)
                    .join(UserRow, UserRow.id == UserSessionRow.user_id)
                    .where(
                        UserSessionRow.token_hash == th,
                        UserSessionRow.revoked_at.is_(None),
                        UserSessionRow.expires_at > now,
                        UserRow.disabled.is_(False),
                    )
                )
            ).first()
            if pair is None:
                return None
            sess, user = pair
            ws_rows = (
                await session.execute(
                    select(WorkspaceRow, WorkspaceMemberRow.role)
                    .join(WorkspaceMemberRow, WorkspaceMemberRow.workspace_id == WorkspaceRow.id)
                    .where(WorkspaceMemberRow.user_id == user.id)
                    .order_by(WorkspaceRow.created_at)
                )
            ).all()
        return {
            "session_id": sess.id,
            "csrf_token": sess.csrf_token,
            "user": _user_dict(user),
            "workspaces": [
                {"id": ws.id, "name": ws.name, "slug": ws.slug, "role": role}
                for ws, role in ws_rows
            ],
        }

    async def logout(self, session_token: str | None, now: datetime) -> None:
        if not session_token:
            return
        th = _digest(session_token)
        async with self.database.session() as session, session.begin():
            await session.execute(
                update(UserSessionRow)
                .where(UserSessionRow.token_hash == th, UserSessionRow.revoked_at.is_(None))
                .values(revoked_at=now)
            )

    async def create_project(
        self,
        *,
        user_id: str,
        name: str,
        workspace_id: str | None,
        default_environment: str,
        technology: str,
        slo_target: float,
        latency_threshold_ms: int,
        error_rate_alert_threshold: float,
        now: datetime,
    ) -> dict[str, Any]:
        proj_id = f"proj_{uuid4().hex[:20]}"
        env = slugify(default_environment, "production")[:40]
        slug = f"{slugify(name, 'app')}-{uuid4().hex[:6]}"
        async with self.database.session() as session, session.begin():
            ws_query = (
                select(WorkspaceMemberRow)
                .where(WorkspaceMemberRow.user_id == user_id)
                .order_by(WorkspaceMemberRow.created_at)
            )
            if workspace_id:
                ws_query = ws_query.where(WorkspaceMemberRow.workspace_id == workspace_id)
            member = await session.scalar(ws_query)
            if member is None:
                raise AuthError("Workspace access denied", status_code=403)
            count = len(
                list(
                    await session.scalars(
                        select(ProjectRow.id).where(ProjectRow.workspace_id == member.workspace_id)
                    )
                )
            )
            if count >= self.max_projects_per_workspace:
                raise QuotaError("Free-tier project limit per workspace reached")
            row = ProjectRow(
                id=proj_id,
                workspace_id=member.workspace_id,
                name=name.strip()[:120] or "Unnamed App",
                slug=slug,
                default_environment=env,
                technology=technology.strip().lower()[:60] or "nodejs",
                slo_target=slo_target,
                latency_threshold_ms=latency_threshold_ms,
                error_rate_alert_threshold=error_rate_alert_threshold,
                created_at=now,
            )
            session.add(row)
        return _project_dict(row)

    async def list_projects(self, user_id: str) -> list[dict[str, Any]]:
        async with self.database.session() as session:
            rows = list(
                await session.scalars(
                    select(ProjectRow)
                    .join(
                        WorkspaceMemberRow,
                        WorkspaceMemberRow.workspace_id == ProjectRow.workspace_id,
                    )
                    .where(WorkspaceMemberRow.user_id == user_id)
                    .order_by(ProjectRow.created_at.desc())
                )
            )
        return [_project_dict(r) for r in rows]

    async def require_project(self, user_id: str, project_id: str) -> dict[str, Any]:
        async with self.database.session() as session:
            row = await session.scalar(
                select(ProjectRow)
                .join(
                    WorkspaceMemberRow,
                    WorkspaceMemberRow.workspace_id == ProjectRow.workspace_id,
                )
                .where(ProjectRow.id == project_id, WorkspaceMemberRow.user_id == user_id)
            )
        if row is None:
            raise AuthError("Project not found or access denied", status_code=404)
        return _project_dict(row)

    async def create_api_key(
        self,
        *,
        user_id: str,
        project_id: str,
        name: str,
        environment: str | None,
        now: datetime,
    ) -> tuple[dict[str, Any], str]:
        project = await self.require_project(user_id, project_id)
        env = slugify(environment or project["default_environment"], "production")[:40]
        raw_secret = f"ph_live_{secrets.token_urlsafe(32)}"
        key_id = f"key_{uuid4().hex[:20]}"
        async with self.database.session() as session, session.begin():
            active = list(
                await session.scalars(
                    select(ProjectApiKeyRow.id).where(
                        ProjectApiKeyRow.project_id == project_id,
                        ProjectApiKeyRow.revoked_at.is_(None),
                    )
                )
            )
            if len(active) >= self.max_keys_per_project:
                raise QuotaError("Maximum active keys per project reached")
            row = ProjectApiKeyRow(
                id=key_id,
                project_id=project_id,
                environment=env,
                name=name.strip()[:120] or f"{env}-ingest-key",
                key_prefix=raw_secret[:14],
                key_hash=_digest(raw_secret),
                scope="telemetry:ingest",
                created_by=user_id,
                created_at=now,
                last_used_at=None,
                revoked_at=None,
            )
            session.add(row)
        return _masked_key_dict(row), raw_secret

    async def list_api_keys(self, *, user_id: str, project_id: str) -> list[dict[str, Any]]:
        await self.require_project(user_id, project_id)
        async with self.database.session() as session:
            rows = list(
                await session.scalars(
                    select(ProjectApiKeyRow)
                    .where(ProjectApiKeyRow.project_id == project_id)
                    .order_by(ProjectApiKeyRow.created_at.desc())
                )
            )
        return [_masked_key_dict(r) for r in rows]

    async def revoke_api_key(
        self, *, user_id: str, project_id: str, key_id: str, now: datetime
    ) -> dict[str, Any]:
        await self.require_project(user_id, project_id)
        async with self.database.session() as session, session.begin():
            row = await session.scalar(
                select(ProjectApiKeyRow).where(
                    ProjectApiKeyRow.id == key_id, ProjectApiKeyRow.project_id == project_id
                )
            )
            if row is None:
                raise AuthError("API key not found", status_code=404)
            if row.revoked_at is None:
                row.revoked_at = now
        return _masked_key_dict(row)

    async def rotate_api_key(
        self, *, user_id: str, project_id: str, key_id: str, now: datetime
    ) -> tuple[dict[str, Any], dict[str, Any], str]:
        revoked = await self.revoke_api_key(
            user_id=user_id, project_id=project_id, key_id=key_id, now=now
        )
        new_key, secret = await self.create_api_key(
            user_id=user_id,
            project_id=project_id,
            name=f"{revoked['name']} (rotated)",
            environment=revoked["environment"],
            now=now,
        )
        return revoked, new_key, secret

    async def authenticate_ingestion_key(
        self, token: str | None, *, payload_bytes: int, now: datetime
    ) -> dict[str, Any] | None:
        if not token or not token.startswith("ph_live_"):
            return None
        kh = _digest(token.strip())
        min_bucket = f"min:{int(now.timestamp()) // 60}"
        day_bucket = f"day:{now.strftime('%Y-%m-%d')}"
        async with self.database.session() as session, session.begin():
            pair = (
                await session.execute(
                    select(ProjectApiKeyRow, ProjectRow)
                    .join(ProjectRow, ProjectRow.id == ProjectApiKeyRow.project_id)
                    .where(
                        ProjectApiKeyRow.key_hash == kh,
                        ProjectApiKeyRow.revoked_at.is_(None),
                    )
                )
            ).first()
            if pair is None:
                return None
            key_row, proj_row = pair

            # Shared PostgreSQL per-project minute + daily usage quotas
            for bucket, req_limit, byte_limit in (
                (min_bucket, self.ingest_rpm_limit, self.ingest_daily_bytes_limit),
                (
                    day_bucket,
                    self.ingest_daily_request_limit,
                    self.ingest_daily_bytes_limit,
                ),
            ):
                counter = await session.scalar(
                    select(ProjectUsageCounterRow)
                    .where(
                        ProjectUsageCounterRow.project_id == proj_row.id,
                        ProjectUsageCounterRow.window_bucket == bucket,
                    )
                    .with_for_update()
                )
                if counter is None:
                    session.add(
                        ProjectUsageCounterRow(
                            project_id=proj_row.id,
                            window_bucket=bucket,
                            requests_count=1,
                            bytes_count=payload_bytes,
                            updated_at=now,
                        )
                    )
                else:
                    if (
                        counter.requests_count >= req_limit
                        or counter.bytes_count + payload_bytes > byte_limit
                    ):
                        raise QuotaError("Project telemetry ingestion rate or daily cap exceeded")
                    counter.requests_count += 1
                    counter.bytes_count += payload_bytes
                    counter.updated_at = now
            key_row.last_used_at = now
        return {
            "key_id": key_row.id,
            "project_id": proj_row.id,
            "workspace_id": proj_row.workspace_id,
            "environment": key_row.environment,
            "slo_target": float(proj_row.slo_target),
            "latency_threshold_ms": int(proj_row.latency_threshold_ms),
            "error_rate_alert_threshold": float(proj_row.error_rate_alert_threshold),
        }

    async def record_customer_telemetry(
        self,
        *,
        scope: dict[str, Any],
        signal_kind: str,
        service_items: list[dict[str, Any]],
        observations: list[dict[str, Any]],
        evidence_items: list[dict[str, Any]],
        errors: list[dict[str, Any]],
        now: datetime,
    ) -> dict[str, Any]:
        project_id = scope["project_id"]
        environment = scope["environment"]
        discovered_ids: set[str] = set()

        async with self.database.session() as session, session.begin():
            existing_svcs = {
                r.service_name: r
                for r in await session.scalars(
                    select(ProjectServiceRow).where(
                        ProjectServiceRow.project_id == project_id,
                        ProjectServiceRow.environment == environment,
                    )
                )
            }
            for item in service_items:
                svc_name = str(item.get("service_name") or "unknown-service")[:120]
                cid = canonical_service_id(project_id, environment, svc_name)
                discovered_ids.add(cid)
                existing_row = existing_svcs.get(svc_name)
                if existing_row is None and len(existing_svcs) >= self.max_services_per_project:
                    raise QuotaError("Free-tier discovered service cardinality limit reached")
                signals_map = dict(existing_row.signals_seen) if existing_row else {}
                signals_map[signal_kind] = now.isoformat()
                await session.execute(
                    insert(ServiceRow)
                    .values(
                        id=cid,
                        name=f"{svc_name} ({environment})",
                        owning_team=project_id,
                        edge_path=True,
                        critical_path=True,
                        created_at=now,
                        project_id=project_id,
                        environment=environment,
                        logical_name=svc_name,
                    )
                    .on_conflict_do_nothing()
                )
                if existing_row is None:
                    new_ps = ProjectServiceRow(
                        id=cid,
                        project_id=project_id,
                        environment=environment,
                        service_name=svc_name,
                        service_instance=str(item.get("instance") or "")[:160],
                        service_version=str(item.get("version") or "unknown")[:80],
                        signals_seen=signals_map,
                        first_seen_at=now,
                        last_seen_at=now,
                    )
                    session.add(new_ps)
                    existing_svcs[svc_name] = new_ps
                else:
                    existing_row.signals_seen = signals_map
                    if item.get("version"):
                        existing_row.service_version = str(item["version"])[:80]
                    if item.get("instance"):
                        existing_row.service_instance = str(item["instance"])[:160]
                    existing_row.last_seen_at = now

            if observations:
                await session.execute(insert(ObservationRow).on_conflict_do_nothing(), observations)
            if evidence_items:
                await session.execute(insert(EvidenceRow).on_conflict_do_nothing(), evidence_items)
            for err in errors:
                svc_name = str(err["service_name"])[:120]
                cid = canonical_service_id(project_id, environment, svc_name)
                fp = error_fingerprint(
                    svc_name,
                    str(err.get("route") or "/"),
                    str(err.get("exception_type") or "Error"),
                    str(err.get("message") or ""),
                )
                existing_err = await session.scalar(
                    select(ProjectErrorRow)
                    .where(
                        ProjectErrorRow.project_id == project_id,
                        ProjectErrorRow.fingerprint == fp,
                    )
                    .with_for_update()
                )
                clean_msg = sanitize_text_message(str(err.get("message") or ""))
                clean_stack = sanitize_text_message(str(err.get("stack_trace") or ""), max_len=2400)
                if existing_err is None:
                    session.add(
                        ProjectErrorRow(
                            id=f"err_{uuid4().hex[:20]}",
                            project_id=project_id,
                            environment=environment,
                            service_id=cid,
                            service_name=svc_name,
                            fingerprint=fp,
                            exception_type=str(err.get("exception_type") or "Error")[:160],
                            message=clean_msg,
                            route=str(err.get("route") or "/")[:200],
                            release_version=str(err.get("version") or "unknown")[:80],
                            stack_trace=clean_stack,
                            occurrence_count=1,
                            first_seen_at=now,
                            last_seen_at=now,
                            sample_trace_id=err.get("trace_id"),
                            incident_id=None,
                        )
                    )
                else:
                    existing_err.occurrence_count += 1
                    existing_err.last_seen_at = now
                    if err.get("trace_id"):
                        existing_err.sample_trace_id = err["trace_id"]
                    if clean_stack:
                        existing_err.stack_trace = clean_stack

        return {
            "accepted": len(evidence_items) or len(observations),
            "discovered_services": sorted(discovered_ids),
        }

    async def integration_status(
        self, *, user_id: str, project_id: str, otlp_endpoint: str, now: datetime
    ) -> dict[str, Any]:
        project = await self.require_project(user_id, project_id)
        async with self.database.session() as session:
            keys = list(
                await session.scalars(
                    select(ProjectApiKeyRow).where(
                        ProjectApiKeyRow.project_id == project_id,
                        ProjectApiKeyRow.revoked_at.is_(None),
                    )
                )
            )
            svcs = list(
                await session.scalars(
                    select(ProjectServiceRow).where(ProjectServiceRow.project_id == project_id)
                )
            )
        last_seen: dict[str, datetime | None] = {"metrics": None, "logs": None, "traces": None}
        for svc in svcs:
            for sig in ("metrics", "logs", "traces"):
                raw_ts = (svc.signals_seen or {}).get(sig)
                if isinstance(raw_ts, str):
                    parsed = datetime.fromisoformat(raw_ts)
                    if last_seen[sig] is None or parsed > last_seen[sig]:  # type: ignore[operator]
                        last_seen[sig] = parsed
        readiness, present, last_received = compute_connection_readiness(
            active_keys=len(keys), signals_last_seen=last_seen, now=now
        )
        return {
            "project_id": project["id"],
            "environment": project["default_environment"],
            "readiness": readiness,
            "signals": {
                sig: {
                    "received": present[sig],
                    "last_received_at": last_seen[sig].isoformat() if last_seen[sig] else None,
                }
                for sig in ("metrics", "logs", "traces")
            },
            "active_keys": len(keys),
            "discovered_services": len(svcs),
            "otlp_endpoint": otlp_endpoint.rstrip("/"),
            "last_received_at": last_received.isoformat() if last_received else None,
        }

    async def list_project_services(self, *, user_id: str, project_id: str) -> list[dict[str, Any]]:
        await self.require_project(user_id, project_id)
        async with self.database.session() as session:
            rows = list(
                await session.scalars(
                    select(ProjectServiceRow)
                    .where(ProjectServiceRow.project_id == project_id)
                    .order_by(ProjectServiceRow.last_seen_at.desc())
                )
            )
        return [
            {
                "id": r.id,
                "project_id": r.project_id,
                "environment": r.environment,
                "service_name": r.service_name,
                "service_instance": r.service_instance,
                "service_version": r.service_version,
                "signals_seen": r.signals_seen,
                "first_seen_at": r.first_seen_at.isoformat(),
                "last_seen_at": r.last_seen_at.isoformat(),
            }
            for r in rows
        ]

    async def list_project_errors(
        self, *, user_id: str, project_id: str, service_id: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        await self.require_project(user_id, project_id)
        stmt = (
            select(ProjectErrorRow)
            .where(ProjectErrorRow.project_id == project_id)
            .order_by(ProjectErrorRow.last_seen_at.desc())
            .limit(min(max(limit, 1), 100))
        )
        if service_id:
            stmt = stmt.where(ProjectErrorRow.service_id == service_id)
        async with self.database.session() as session:
            rows = list(await session.scalars(stmt))
        return [
            {
                "id": r.id,
                "project_id": r.project_id,
                "environment": r.environment,
                "service_id": r.service_id,
                "service_name": r.service_name,
                "fingerprint": r.fingerprint,
                "exception_type": r.exception_type,
                "message": r.message,
                "route": r.route,
                "release_version": r.release_version,
                "stack_trace": r.stack_trace,
                "occurrence_count": r.occurrence_count,
                "first_seen_at": r.first_seen_at.isoformat(),
                "last_seen_at": r.last_seen_at.isoformat(),
                "sample_trace_id": r.sample_trace_id,
                "incident_id": r.incident_id,
            }
            for r in rows
        ]

    async def list_project_telemetry(
        self,
        *,
        user_id: str,
        project_id: str,
        signal: str,
        service_id: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        await self.require_project(user_id, project_id)
        kind_map = {"metrics": "metric", "logs": "log", "traces": "trace"}
        ev_type = kind_map.get(signal, "log")
        async with self.database.session() as session:
            svc_ids = list(
                await session.scalars(
                    select(ProjectServiceRow.id).where(ProjectServiceRow.project_id == project_id)
                )
            )
            if service_id and service_id not in svc_ids:
                return {
                    "signal": signal,
                    "items": [],
                    "gaps": [
                        {"source": signal, "reason": "service_not_in_project", "retryable": False}
                    ],
                }
            target_svcs = [service_id] if service_id else svc_ids
            if not target_svcs:
                return {
                    "signal": signal,
                    "items": [],
                    "gaps": [
                        {"source": signal, "reason": "no_discovered_services", "retryable": True}
                    ],
                }
            rows = list(
                await session.scalars(
                    select(EvidenceRow)
                    .join(ObservationRow, ObservationRow.id == EvidenceRow.observation_id)
                    .where(
                        ObservationRow.service_id.in_(target_svcs),
                        ObservationRow.payload["project_id"].astext == project_id,
                        EvidenceRow.evidence_type == ev_type,
                    )
                    .order_by(EvidenceRow.occurred_at.desc())
                    .limit(min(max(limit, 1), 100))
                )
            )
        items = [
            {
                "id": r.id,
                "type": r.evidence_type,
                "source": r.source,
                "locator": r.locator,
                "occurred_at": r.occurred_at.isoformat(),
                "provenance": r.payload.get("provenance", "customer-otlp"),
                "service_id": r.payload.get("service_id"),
                "service_name": r.payload.get("service_name"),
                "attributes": sanitize_telemetry_attributes(r.payload.get("attributes") or {}),
            }
            for r in rows
        ]
        gaps = (
            []
            if items
            else [
                {"source": signal, "reason": f"no_{ev_type}_evidence_in_window", "retryable": True}
            ]
        )
        return {"signal": signal, "items": items, "gaps": gaps}

    async def project_reliability(
        self,
        *,
        user_id: str,
        project_id: str,
        minutes: int,
        service_id: str | None,
        now: datetime,
    ) -> dict[str, Any]:
        project = await self.require_project(user_id, project_id)
        start = now - timedelta(minutes=min(max(minutes, 5), 1440))
        async with self.database.session() as session:
            ps_rows = list(
                await session.scalars(
                    select(ProjectServiceRow).where(ProjectServiceRow.project_id == project_id)
                )
            )
            svc_map = {r.id: r for r in ps_rows}
            if service_id and service_id not in svc_map:
                raise AuthError("Service not found in project", status_code=404)
            target_ids = [service_id] if service_id else list(svc_map.keys())
            obs_rows = (
                list(
                    await session.scalars(
                        select(ObservationRow)
                        .where(
                            ObservationRow.service_id.in_(target_ids),
                            ObservationRow.payload["project_id"].astext == project_id,
                            ObservationRow.observation_type == "request",
                            ObservationRow.observed_at >= start,
                            ObservationRow.observed_at <= now,
                        )
                        .order_by(ObservationRow.observed_at.asc())
                    )
                )
                if target_ids
                else []
            )
            observation_ids = [row.id for row in obs_rows]
            evidence_ids = (
                list(
                    await session.scalars(
                        select(EvidenceRow.id)
                        .where(EvidenceRow.observation_id.in_(observation_ids))
                        .order_by(EvidenceRow.occurred_at.desc())
                        .limit(50)
                    )
                )
                if observation_ids
                else []
            )

        attempts: list[Attempt] = []
        durations: list[float] = []
        per_min: dict[datetime, dict[str, Any]] = {}
        for row in obs_rows:
            attrs = row.payload.get("attributes") or {}
            status_code = attrs.get("status_code")
            failed = row.payload.get("outcome") == "error" or (
                isinstance(status_code, int) and status_code >= 500
            )
            dur_val = attrs.get("duration_ms")
            dec_dur = (
                Decimal(str(round(float(dur_val), 3)))
                if isinstance(dur_val, (int, float))
                else None
            )
            if dec_dur is not None:
                durations.append(float(dec_dur))
            attempts.append(
                Attempt(
                    context=project_id,
                    service=row.service_id,
                    route=str(attrs.get("route") or "/"),
                    request=str(attrs.get("request_id") or row.id),
                    number=1,
                    at=row.observed_at,
                    failed=bool(failed),
                    evidence=row.id,
                    final=True,
                    duration_ms=dec_dur,
                    status=status_code if isinstance(status_code, int) else None,
                )
            )
            bucket = row.observed_at.replace(second=0, microsecond=0)
            entry = per_min.setdefault(bucket, {"eligible": 0, "failed": 0, "durations": []})
            entry["eligible"] += 1
            if failed:
                entry["failed"] += 1
            if dec_dur is not None:
                entry["durations"].append(float(dec_dur))

        slo_cfg = SLOConfiguration(
            target=float(project["slo_target"]),
            error_budget_window_days=30,
            tiers=(
                BurnRateTier(1, 60, 5, 14.4),
                BurnRateTier(2, 360, 30, 6.0),
                BurnRateTier(3, 1_440, 120, 3.0),
                BurnRateTier(4, 4_320, 360, 1.0),
            ),
            exclusions=("active_canary_route", "local_rate_limit", "retry_deduplication"),
            low_traffic=LowTrafficPolicy(minimum_requests=5, no_data_is_alert=False),
        )
        cov = [Coverage(start, now, f"cust-cov:{project_id}")] if obs_rows else []
        ev = Evaluator(
            attempts,
            cov,
            slo_cfg,
            edge=True,
            latency_ms=Decimal(str(project["latency_threshold_ms"])),
            latency_target=Fraction(95, 100),
            merchant_minimum=1,
        ).evaluate(
            now,
            min(max(minutes, 5), 1440),
            method="occurrences",
            slice_minutes=60,
            slice_target=Fraction(999, 1000),
        )
        win = ev["window"]
        lat = ev["latency"]
        total_req = win["eligible"]
        failed_req = win["failed"]
        avail = float(win["sli"]) if win["sli"] is not None else None
        err_rate = float(win["error_rate"]) if win["error_rate"] is not None else None
        burn = float(win["burn"]) if win["burn"] is not None else None
        window_secs = max(1, int((now - start).total_seconds()))
        rps = round(total_req / window_secs, 4) if total_req else 0.0

        series = []
        for ts_key in sorted(per_min):
            b = per_min[ts_key]
            durs = sorted(b["durations"])
            p95 = durs[max(0, int(len(durs) * 0.95) - 1)] if durs else None
            series.append(
                {
                    "timestamp": ts_key.isoformat(),
                    "requests": b["eligible"],
                    "failed": b["failed"],
                    "errors": b["failed"],
                    "availability": round((b["eligible"] - b["failed"]) / b["eligible"], 6)
                    if b["eligible"]
                    else None,
                    "p95_ms": round(p95, 2) if p95 is not None else None,
                }
            )

        window_summary = {
            "minutes": min(max(minutes, 5), 1440),
            "start": start.isoformat(),
            "end": now.isoformat(),
            "total_requests": total_req,
            "successful_requests": win["successful"],
            "failed_requests": failed_req,
            "availability": round(avail, 6) if avail is not None else None,
            "error_rate": round(err_rate, 6) if err_rate is not None else None,
            "burn_rate": round(burn, 4) if burn is not None else None,
            "error_budget_consumed": None,
            "complete": bool(obs_rows),
        }
        return {
            "project_id": project_id,
            "window_minutes": min(max(minutes, 5), 1440),
            "window": window_summary,
            "slo_target": project["slo_target"],
            "latency_threshold_ms": project["latency_threshold_ms"],
            "total_requests": total_req,
            "successful_requests": win["successful"],
            "failed_requests": failed_req,
            "availability": round(avail, 6) if avail is not None else None,
            "error_rate": round(err_rate, 6) if err_rate is not None else None,
            "rps": rps,
            "burn_rate": round(burn, 4) if burn is not None else None,
            "error_budget_consumed": None,  # 30-day history incomplete for newly connected apps
            "incomplete_long_window_note": (
                "Full 30-day SLO history is incomplete for newly connected applications; "
                "metrics reflect live observed window only."
            ),
            "latency": {
                "p50_ms": float(lat["p50"]) if lat.get("p50") is not None else None,
                "p95_ms": float(lat["p95"]) if lat.get("p95") is not None else None,
                "p99_ms": float(lat["p99"]) if lat.get("p99") is not None else None,
                "violated": lat.get("violated"),
            },
            "services": [
                {
                    "id": r.id,
                    "project_id": r.project_id,
                    "service_name": r.service_name,
                    "logical_name": r.service_name,
                    "canonical_service_id": r.id,
                    "environment": r.environment,
                    "service_instance": r.service_instance,
                    "service_version": r.service_version,
                    "signals_seen": r.signals_seen,
                    "first_seen_at": r.first_seen_at.isoformat(),
                    "last_seen_at": r.last_seen_at.isoformat(),
                }
                for r in ps_rows
            ],
            "evaluations": [],
            "series": series,
            "evidence_ids": evidence_ids,
        }

    async def list_project_incidents(
        self, *, user_id: str, project_id: str, limit: int = 50
    ) -> list[dict[str, Any]]:
        await self.require_project(user_id, project_id)
        async with self.database.session() as session:
            rows = (
                await session.execute(
                    select(IncidentRow, IncidentProjectionRow)
                    .outerjoin(
                        IncidentProjectionRow, IncidentProjectionRow.incident_id == IncidentRow.id
                    )
                    .where(IncidentRow.project_id == project_id)
                    .order_by(IncidentRow.created_at.desc())
                    .limit(min(max(limit, 1), 100))
                )
            ).all()
        out = []
        for inc, proj in rows:
            data = dict(proj.data) if proj else {}
            out.append(
                {
                    "id": inc.id,
                    "project_id": inc.project_id,
                    "environment": inc.environment,
                    "service": data.get("service", ""),
                    "service_name": data.get("logical_service", data.get("service", "")),
                    "logical_service": data.get("logical_service", data.get("service", "")),
                    "severity": inc.severity,
                    "status": inc.status,
                    "condition": data.get("condition", "customer_error_spike"),
                    "attribution": data.get("attribution", "pending_investigation"),
                    "summary": inc.summary,
                    "error_budget_consumed": float(inc.error_budget_consumed)
                    if inc.error_budget_consumed is not None
                    else None,
                    "evidence_ids": data.get("evidence_ids", []),
                    "created_at": inc.created_at.isoformat(),
                    "detected_at": data.get("detected_at", inc.created_at.isoformat()),
                    "updated_at": inc.updated_at.isoformat(),
                    "recovery": data.get("customer_recovery"),
                }
            )
        return out

    async def get_project_incident(
        self, *, user_id: str, project_id: str, incident_id: str
    ) -> dict[str, Any]:
        await self.require_project(user_id, project_id)
        async with self.database.session() as session:
            pair = (
                await session.execute(
                    select(IncidentRow, IncidentProjectionRow)
                    .outerjoin(
                        IncidentProjectionRow, IncidentProjectionRow.incident_id == IncidentRow.id
                    )
                    .where(IncidentRow.id == incident_id, IncidentRow.project_id == project_id)
                )
            ).first()
        if pair is None:
            raise AuthError("Incident not found in project", status_code=404)
        inc, proj = pair
        data = dict(proj.data) if proj else {}
        return {
            "id": inc.id,
            "project_id": inc.project_id,
            "environment": inc.environment,
            "service": data.get("service", ""),
            "logical_service": data.get("logical_service", data.get("service", "")),
            "severity": inc.severity,
            "status": inc.status,
            "condition": data.get("condition", "customer_error_spike"),
            "summary": inc.summary,
            "evidence_ids": data.get("evidence_ids", []),
            "created_at": inc.created_at.isoformat(),
            "updated_at": inc.updated_at.isoformat(),
            "diagnosis": data.get("customer_diagnosis"),
            "recommendations": data.get("customer_recommendations"),
            "recovery": data.get("customer_recovery"),
        }

    async def active_project_services_for_monitoring(self) -> list[dict[str, Any]]:
        async with self.database.session() as session:
            rows = (
                await session.execute(
                    select(ProjectServiceRow, ProjectRow, WorkspaceRow.owner_user_id)
                    .join(ProjectRow, ProjectRow.id == ProjectServiceRow.project_id)
                    .join(WorkspaceRow, WorkspaceRow.id == ProjectRow.workspace_id)
                )
            ).all()
        return [
            {
                "service_id": ps.id,
                "service_name": ps.service_name,
                "project_id": ps.project_id,
                "environment": ps.environment,
                "slo_target": float(proj.slo_target),
                "latency_threshold_ms": int(proj.latency_threshold_ms),
                "error_rate_alert_threshold": float(proj.error_rate_alert_threshold),
                "owner_user_id": owner_user_id,
            }
            for ps, proj, owner_user_id in rows
        ]

    async def open_or_update_customer_incident(
        self,
        *,
        project_id: str,
        environment: str,
        service_id: str,
        service_name: str,
        condition: str,
        severity: str,
        summary: str,
        error_rate: float,
        p95_ms: float | None,
        evidence_ids: list[str],
        now: datetime,
    ) -> str | None:
        """Create or update an active incident with service and condition deduplication."""
        async with self.database.session() as session, session.begin():
            existing = await session.execute(
                select(IncidentRow, IncidentProjectionRow)
                .join(IncidentProjectionRow, IncidentProjectionRow.incident_id == IncidentRow.id)
                .where(
                    IncidentRow.project_id == project_id,
                    IncidentRow.status.not_in(["RESOLVED"]),
                )
            )
            for inc, proj in existing.all():
                pdata = proj.data or {}
                if pdata.get("service") == service_id and pdata.get("condition") == condition:
                    merged_ev = list(
                        dict.fromkeys([*(pdata.get("evidence_ids") or []), *evidence_ids])
                    )[:50]
                    proj.data = pdata | {
                        "evidence_ids": merged_ev,
                        "error_rate": error_rate,
                        "p95_ms": p95_ms,
                        "last_evaluated_at": now.isoformat(),
                    }
                    proj.updated_at = now
                    inc.updated_at = now
                    inc.summary = summary
                    return inc.id

            inc_id = f"incident-{uuid4().hex}"
            session.add(
                IncidentRow(
                    id=inc_id,
                    summary=summary,
                    severity=severity,
                    status="DETECTED",
                    autonomy_level="L0",
                    aggregate_version=1,
                    error_budget_consumed=None,
                    created_at=now,
                    updated_at=now,
                    project_id=project_id,
                    environment=environment,
                )
            )
            session.add(
                IncidentProjectionRow(
                    incident_id=inc_id,
                    projection_version=1,
                    data={
                        "id": inc_id,
                        "project_id": project_id,
                        "environment": environment,
                        "service": service_id,
                        "logical_service": service_name,
                        "severity": severity,
                        "status": "DETECTED",
                        "condition": condition,
                        "summary": summary,
                        "error_rate": error_rate,
                        "p95_ms": p95_ms,
                        "evidence_ids": evidence_ids[:50],
                        "provenance": "customer-otlp",
                        "detected_at": now.isoformat(),
                    },
                    updated_at=now,
                )
            )
            session.add(
                EventStoreRow(
                    event_id=f"evt-{uuid4().hex}",
                    aggregate_id=inc_id,
                    aggregate_version=1,
                    event_type="customer.incident.detected",
                    correlation_id=inc_id,
                    causation_id=None,
                    occurred_at=now,
                    payload={
                        "project_id": project_id,
                        "environment": environment,
                        "service_id": service_id,
                        "service_name": service_name,
                        "condition": condition,
                        "severity": severity,
                        "error_rate": error_rate,
                    },
                )
            )
            return inc_id

    async def save_incident_diagnosis(
        self,
        *,
        project_id: str,
        incident_id: str,
        diagnosis: dict[str, Any],
        recommendations: dict[str, Any],
        new_status: str,
        now: datetime,
    ) -> None:
        async with self.database.session() as session, session.begin():
            pair = (
                await session.execute(
                    select(IncidentRow, IncidentProjectionRow)
                    .join(
                        IncidentProjectionRow, IncidentProjectionRow.incident_id == IncidentRow.id
                    )
                    .where(IncidentRow.id == incident_id, IncidentRow.project_id == project_id)
                    .with_for_update()
                )
            ).first()
            if pair is None:
                return
            inc, proj = pair
            inc.status = new_status
            inc.updated_at = now
            inc.aggregate_version += 1
            proj.data = dict(proj.data) | {
                "status": new_status,
                "customer_diagnosis": diagnosis,
                "customer_recommendations": recommendations,
            }
            proj.projection_version += 1
            proj.updated_at = now

    async def save_incident_recovery(
        self,
        *,
        project_id: str,
        incident_id: str,
        recovery: dict[str, Any],
        now: datetime,
    ) -> None:
        async with self.database.session() as session, session.begin():
            pair = (
                await session.execute(
                    select(IncidentRow, IncidentProjectionRow)
                    .join(
                        IncidentProjectionRow, IncidentProjectionRow.incident_id == IncidentRow.id
                    )
                    .where(IncidentRow.id == incident_id, IncidentRow.project_id == project_id)
                    .with_for_update()
                )
            ).first()
            if pair is None:
                return
            inc, proj = pair
            if recovery.get("symptoms_recovered") and inc.status in {
                "DETECTED",
                "ATTRIBUTING",
                "ATTRIBUTED",
                "NEEDS_REVIEW",
            }:
                inc.status = "VERIFYING"
            inc.updated_at = now
            proj.data = dict(proj.data) | {
                "status": inc.status,
                "customer_recovery": recovery,
            }
            proj.updated_at = now
