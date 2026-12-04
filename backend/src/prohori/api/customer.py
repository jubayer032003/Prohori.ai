"""Customer identity, project, and authenticated OTLP/HTTP driving adapter."""

from __future__ import annotations

import json
import zlib
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

import httpx
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from prohori.adapters.persistence.customer import AuthError, QuotaError, SqlCustomerStore
from prohori.application.agent.tools import ToolRefusal
from prohori.application.customer_ingestion import normalize_otlp, scope_otlp_payload
from prohori.domain.customer import evaluate_customer_recovery
from prohori.domain.exceptions import InvalidTransition

router = APIRouter(tags=["customer"])
SESSION_COOKIE = "prohori_session"
MAX_COMPRESSED = 1024 * 1024
MAX_DECOMPRESSED = 4 * 1024 * 1024


def _decompress_gzip_bounded(payload: bytes, limit: int = MAX_DECOMPRESSED) -> bytes:
    """Decompress gzip without allowing an attacker-controlled expansion past ``limit``."""
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        output = decoder.decompress(payload, limit + 1)
        if len(output) > limit or decoder.unconsumed_tail:
            raise HTTPException(413, "Decompressed OTLP payload exceeds 4 MiB")
        output += decoder.flush(limit + 1 - len(output))
    except zlib.error as exc:
        raise HTTPException(400, "Malformed gzip payload") from exc
    if len(output) > limit:
        raise HTTPException(413, "Decompressed OTLP payload exceeds 4 MiB")
    if not decoder.eof:
        raise HTTPException(400, "Malformed gzip payload")
    return output


class RegisterInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    password: str = Field(min_length=8, max_length=256)
    display_name: str = Field(min_length=1, max_length=120)
    workspace_name: str | None = Field(default=None, min_length=1, max_length=120)


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    password: str = Field(min_length=1, max_length=256)


class ProjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    workspace_id: str | None = Field(default=None, max_length=100)
    default_environment: str = Field(default="production", pattern=r"^[a-zA-Z0-9_-]{1,40}$")
    technology: str = Field(default="nodejs", pattern=r"^[a-zA-Z0-9_.-]{1,60}$")


class KeyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(default="Default ingestion key", min_length=1, max_length=120)
    environment: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{1,40}$")


class InvestigateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reasoning_mode: Literal["auto", "groq", "deterministic"] = "auto"


def _store(request: Request) -> SqlCustomerStore:
    return request.app.state.customer


def _set_cookie(response: Response, value: str, request: Request) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        value,
        httponly=True,
        secure=request.app.state.settings.environment != "development",
        samesite="lax",
        max_age=7 * 24 * 60 * 60,
        path="/",
    )


async def _session(
    request: Request, token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None
) -> dict[str, Any]:
    found = await _store(request).get_session(token, datetime.now(UTC))
    if found is None:
        raise HTTPException(401, "Authentication required")
    return found


async def _csrf_session(
    request: Request,
    csrf: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> dict[str, Any]:
    found = await _session(request, token)
    if not csrf or not secrets_equal(csrf, found["csrf_token"]):
        raise HTTPException(403, "CSRF token is missing or invalid")
    return found


def secrets_equal(left: str, right: str) -> bool:
    import hmac

    return hmac.compare_digest(left.encode(), right.encode())


def _raise_customer(exc: Exception) -> None:
    if isinstance(exc, (AuthError, QuotaError)):
        raise HTTPException(exc.status_code, str(exc)) from exc
    if isinstance(exc, IntegrityError):
        raise HTTPException(409, "The requested resource conflicts with existing state") from exc
    if isinstance(exc, SQLAlchemyError):
        raise HTTPException(503, "Customer data store unavailable") from exc
    raise exc


@router.post("/api/v1/auth/register", status_code=201)
async def register(request: Request, response: Response, payload: RegisterInput) -> dict:
    try:
        result = await _store(request).register(**payload.model_dump(), now=datetime.now(UTC))
    except Exception as exc:
        _raise_customer(exc)
    _set_cookie(response, result.pop("session_token"), request)
    return result


@router.post("/api/v1/auth/login")
async def login(request: Request, response: Response, payload: LoginInput) -> dict:
    try:
        result = await _store(request).login(**payload.model_dump(), now=datetime.now(UTC))
    except Exception as exc:
        _raise_customer(exc)
    _set_cookie(response, result.pop("session_token"), request)
    return result


@router.post("/api/v1/auth/logout")
async def logout(request: Request, response: Response) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    found = await _csrf_session(request, request.headers.get("X-CSRF-Token"), token)
    await _store(request).logout(token, datetime.now(UTC))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": bool(found)}


@router.get("/api/v1/auth/me")
async def me(session: Annotated[dict, Depends(_session)]) -> dict:
    return {
        "user": session["user"],
        "workspaces": session["workspaces"],
        "csrf_token": session["csrf_token"],
    }


@router.get("/api/v1/projects")
async def projects(request: Request, session: Annotated[dict, Depends(_session)]) -> dict:
    return {"items": await _store(request).list_projects(session["user"]["id"])}


@router.post("/api/v1/projects", status_code=201)
async def create_project(
    request: Request, payload: ProjectInput, session: Annotated[dict, Depends(_csrf_session)]
) -> dict:
    try:
        now = datetime.now(UTC)
        project = await _store(request).create_project(
            user_id=session["user"]["id"],
            **payload.model_dump(),
            slo_target=request.app.state.settings.customer_default_slo_target,
            latency_threshold_ms=request.app.state.settings.customer_default_latency_threshold_ms,
            error_rate_alert_threshold=(
                request.app.state.settings.customer_default_error_rate_alert_threshold
            ),
            now=now,
        )
        key, secret = await _store(request).create_api_key(
            user_id=session["user"]["id"],
            project_id=project["id"],
            name="Default ingestion key",
            environment=project["default_environment"],
            now=now,
        )
        return {"project": project, "api_key": {"key": key, "secret": secret}}
    except Exception as exc:
        _raise_customer(exc)


async def _project(request: Request, project_id: str, session: dict) -> dict:
    try:
        return await _store(request).require_project(session["user"]["id"], project_id)
    except Exception as exc:
        _raise_customer(exc)


@router.get("/api/v1/projects/{project_id}")
async def project(
    request: Request, project_id: str, session: Annotated[dict, Depends(_session)]
) -> dict:
    item = await _project(request, project_id, session)
    return {
        "project": item,
        "limits": {
            "projects_per_workspace": (
                request.app.state.settings.customer_max_projects_per_workspace
            ),
            "keys_per_project": request.app.state.settings.customer_max_keys_per_project,
            "services": request.app.state.settings.customer_max_services_per_project,
            "ingestion_rpm": request.app.state.settings.customer_ingest_rpm,
            "daily_requests": request.app.state.settings.customer_ingest_daily_requests,
            "daily_bytes": request.app.state.settings.customer_ingest_daily_bytes,
        },
    }


@router.get("/api/v1/projects/{project_id}/keys")
async def keys(
    request: Request, project_id: str, session: Annotated[dict, Depends(_session)]
) -> dict:
    return {
        "items": await _store(request).list_api_keys(
            user_id=session["user"]["id"], project_id=project_id
        )
    }


@router.post("/api/v1/projects/{project_id}/keys", status_code=201)
async def create_key(
    request: Request,
    project_id: str,
    payload: KeyInput,
    session: Annotated[dict, Depends(_csrf_session)],
) -> dict:
    try:
        key, secret = await _store(request).create_api_key(
            user_id=session["user"]["id"],
            project_id=project_id,
            name=payload.name,
            environment=payload.environment,
            now=datetime.now(UTC),
        )
        return {"key": key, "secret": secret}
    except Exception as exc:
        _raise_customer(exc)


@router.post("/api/v1/projects/{project_id}/keys/{key_id}/revoke")
async def revoke_key(
    request: Request, project_id: str, key_id: str, session: Annotated[dict, Depends(_csrf_session)]
) -> dict:
    try:
        key = await _store(request).revoke_api_key(
            user_id=session["user"]["id"],
            project_id=project_id,
            key_id=key_id,
            now=datetime.now(UTC),
        )
        return {"key": key}
    except Exception as exc:
        _raise_customer(exc)


@router.post("/api/v1/projects/{project_id}/keys/{key_id}/rotate")
async def rotate_key(
    request: Request, project_id: str, key_id: str, session: Annotated[dict, Depends(_csrf_session)]
) -> dict:
    try:
        revoked, key, secret = await _store(request).rotate_api_key(
            user_id=session["user"]["id"],
            project_id=project_id,
            key_id=key_id,
            now=datetime.now(UTC),
        )
        return {"revoked_key": revoked, "key": key, "secret": secret}
    except Exception as exc:
        _raise_customer(exc)


@router.get("/api/v1/projects/{project_id}/integration-status")
async def integration_status(
    request: Request, project_id: str, session: Annotated[dict, Depends(_session)]
) -> dict:
    return await _store(request).integration_status(
        user_id=session["user"]["id"],
        project_id=project_id,
        otlp_endpoint=request.app.state.settings.public_ingestion_url,
        now=datetime.now(UTC),
    )


@router.get("/api/v1/projects/{project_id}/services")
async def services(
    request: Request, project_id: str, session: Annotated[dict, Depends(_session)]
) -> dict:
    return {
        "items": await _store(request).list_project_services(
            user_id=session["user"]["id"], project_id=project_id
        )
    }


@router.get("/api/v1/projects/{project_id}/errors")
async def errors(
    request: Request,
    project_id: str,
    session: Annotated[dict, Depends(_session)],
    service_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict:
    return {
        "items": await _store(request).list_project_errors(
            user_id=session["user"]["id"], project_id=project_id, service_id=service_id, limit=limit
        )
    }


@router.get("/api/v1/projects/{project_id}/telemetry")
async def telemetry(
    request: Request,
    project_id: str,
    signal: Literal["metrics", "logs", "traces"],
    session: Annotated[dict, Depends(_session)],
    service_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict:
    return await _store(request).list_project_telemetry(
        user_id=session["user"]["id"],
        project_id=project_id,
        signal=signal,
        service_id=service_id,
        limit=limit,
    )


@router.get("/api/v1/projects/{project_id}/reliability")
async def reliability(
    request: Request,
    project_id: str,
    session: Annotated[dict, Depends(_session)],
    minutes: Annotated[int, Query(ge=5, le=1440)] = 60,
    service_id: str | None = None,
) -> dict:
    return await _store(request).project_reliability(
        user_id=session["user"]["id"],
        project_id=project_id,
        minutes=minutes,
        service_id=service_id,
        now=datetime.now(UTC),
    )


@router.get("/api/v1/projects/{project_id}/incidents")
async def incidents(
    request: Request, project_id: str, session: Annotated[dict, Depends(_session)]
) -> dict:
    return {
        "items": await _store(request).list_project_incidents(
            user_id=session["user"]["id"], project_id=project_id
        )
    }


@router.post("/api/v1/projects/{project_id}/incidents/{incident_id}/investigate", status_code=202)
async def investigate(
    request: Request,
    project_id: str,
    incident_id: str,
    payload: InvestigateInput,
    session: Annotated[dict, Depends(_csrf_session)],
) -> dict:
    incident = await _store(request).get_project_incident(
        user_id=session["user"]["id"], project_id=project_id, incident_id=incident_id
    )
    mode = "live_ai" if payload.reasoning_mode in {"auto", "groq"} else "deterministic"
    try:
        queued = await request.app.state.agent.start(
            incident_id, session["user"]["id"], reasoning_mode=mode
        )
    except (LookupError, ValueError, InvalidTransition, ToolRefusal) as exc:
        raise HTTPException(409, f"Incident investigation could not start: {exc}") from exc
    investigation = {
        "id": queued.get("id", queued.get("investigation_id", "")),
        "incident_id": incident_id,
        "status": str(queued.get("state", queued.get("status", "queued"))),
        "reasoning_mode": queued.get("reasoning_mode", mode),
        "created_at": queued.get("created_at"),
        "completed_at": None,
        "telemetry_only": True,
    }
    return {
        "investigation": investigation,
        "session": queued,
        "diagnosis": incident.get("diagnosis")
        or "Investigation queued; diagnosis will be available after bounded agent processing.",
        "recommendations": incident.get("recommendations") or [],
        "recovery": incident.get("recovery"),
    }


@router.post("/api/v1/projects/{project_id}/incidents/{incident_id}/verify-recovery")
async def verify_recovery(
    request: Request,
    project_id: str,
    incident_id: str,
    session: Annotated[dict, Depends(_csrf_session)],
) -> dict:
    incident = await _store(request).get_project_incident(
        user_id=session["user"]["id"], project_id=project_id, incident_id=incident_id
    )
    reliability = await _store(request).project_reliability(
        user_id=session["user"]["id"],
        project_id=project_id,
        minutes=60,
        service_id=incident.get("service") or None,
        now=datetime.now(UTC),
    )
    recovery = evaluate_customer_recovery(
        eligible=int(reliability.get("total_requests") or 0),
        failed=int(reliability.get("failed_requests") or 0),
        slo_target=float(reliability["slo_target"]),
        p95_ms=(reliability.get("latency") or {}).get("p95_ms"),
        latency_threshold_ms=int(reliability["latency_threshold_ms"]),
        cause_evidence_connected=False,
    )
    await _store(request).save_incident_recovery(
        project_id=project_id,
        incident_id=incident_id,
        recovery=recovery,
        now=datetime.now(UTC),
    )
    return recovery


def _decode_otlp(signal: str, raw: bytes, content_type: str) -> dict[str, Any]:
    if content_type.startswith("application/json"):
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("OTLP JSON root must be an object")
        return value
    if not content_type.startswith("application/x-protobuf"):
        raise HTTPException(415, "Use application/x-protobuf or application/json")
    from google.protobuf.json_format import MessageToDict

    if signal == "metrics":
        from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import (
            ExportMetricsServiceRequest,
        )

        message = ExportMetricsServiceRequest()
    elif signal == "logs":
        from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest

        message = ExportLogsServiceRequest()
    else:
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
            ExportTraceServiceRequest,
        )

        message = ExportTraceServiceRequest()
    message.ParseFromString(raw)
    return MessageToDict(message, preserving_proto_field_name=False)


def _otlp_response(signal: str, content_type: str) -> Response:
    if content_type.startswith("application/json"):
        return Response(content="{}", media_type="application/json")
    if signal == "metrics":
        from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import (
            ExportMetricsServiceResponse,
        )

        body = ExportMetricsServiceResponse().SerializeToString()
    elif signal == "logs":
        from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceResponse

        body = ExportLogsServiceResponse().SerializeToString()
    else:
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
            ExportTraceServiceResponse,
        )

        body = ExportTraceServiceResponse().SerializeToString()
    return Response(content=body, media_type="application/x-protobuf")


def _encode_otlp(signal: str, payload: dict[str, Any]) -> bytes:
    from google.protobuf.json_format import ParseDict

    if signal == "metrics":
        from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import (
            ExportMetricsServiceRequest,
        )

        message = ExportMetricsServiceRequest()
    elif signal == "logs":
        from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest

        message = ExportLogsServiceRequest()
    else:
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
            ExportTraceServiceRequest,
        )

        message = ExportTraceServiceRequest()
    ParseDict(payload, message, ignore_unknown_fields=False)
    return message.SerializeToString()


async def _forward_to_collector(request: Request, signal: str, body: bytes) -> None:
    endpoint = request.app.state.settings.otlp_http_endpoint.rstrip("/")
    try:
        async with httpx.AsyncClient(
            timeout=request.app.state.settings.telemetry_timeout_seconds
        ) as client:
            response = await client.post(
                f"{endpoint}/v1/{signal}",
                content=body,
                headers={"Content-Type": "application/x-protobuf"},
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Private telemetry Collector is unavailable") from exc


@router.post("/v1/{signal}", include_in_schema=True)
async def ingest(
    request: Request,
    signal: Literal["metrics", "logs", "traces"],
    authorization: Annotated[str | None, Header()] = None,
    content_encoding: Annotated[str | None, Header()] = None,
) -> Response:
    compressed = await request.body()
    if len(compressed) > MAX_COMPRESSED:
        raise HTTPException(413, "Compressed OTLP payload exceeds 1 MiB")
    if content_encoding and content_encoding.lower() not in {"gzip", "identity"}:
        raise HTTPException(415, "Unsupported Content-Encoding")
    raw = (
        _decompress_gzip_bounded(compressed)
        if (content_encoding or "").lower() == "gzip"
        else compressed
    )
    if len(raw) > MAX_DECOMPRESSED:
        raise HTTPException(413, "Decompressed OTLP payload exceeds 4 MiB")
    token = (
        authorization[7:].strip() if authorization and authorization.startswith("Bearer ") else None
    )
    try:
        scope = await _store(request).authenticate_ingestion_key(
            token, payload_bytes=len(raw), now=datetime.now(UTC)
        )
    except Exception as exc:
        _raise_customer(exc)
    if scope is None:
        raise HTTPException(
            401, "Invalid or revoked ingestion key", headers={"WWW-Authenticate": "Bearer"}
        )
    content_type = request.headers.get("content-type", "").split(";", 1)[0].lower()
    try:
        decoded = _decode_otlp(signal, raw, content_type)
        normalized = normalize_otlp(signal, decoded, scope, datetime.now(UTC))
        if not normalized["services"]:
            raise ValueError("OTLP payload contains no resource-scoped service")
        if not normalized["evidence"] and not normalized["observations"]:
            raise ValueError("OTLP payload contains no signal records")
        scoped_payload = scope_otlp_payload(signal, decoded, scope)
        forwarded_body = _encode_otlp(signal, scoped_payload)
        await _store(request).record_customer_telemetry(
            scope=scope,
            signal_kind=signal,
            service_items=normalized["services"],
            observations=normalized["observations"],
            evidence_items=normalized["evidence"],
            errors=normalized["errors"],
            now=datetime.now(UTC),
        )
        await _forward_to_collector(request, signal, forwarded_body)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, f"Malformed OTLP {signal} payload") from exc
    return _otlp_response(signal, content_type)
