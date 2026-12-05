"""Minimal connected-application registry and authenticated OTLP/HTTP gateway."""

from __future__ import annotations

import json
import zlib
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

import httpx
from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError

from prohori.adapters.persistence.integrations import SqlIntegrationStore
from prohori.api.investigation import Key, Token, demo_actor
from prohori.application.otlp_gateway import (
    extract_http_metric_observations,
    prepare_scoped_otlp,
)

router = APIRouter(tags=["integrations"])
MAX_COMPRESSED_BYTES = 1024 * 1024
MAX_DECOMPRESSED_BYTES = 4 * 1024 * 1024


class ConnectApplicationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    service_name: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9_.:-]+$")
    environment: str = Field(default="development", pattern=r"^[a-zA-Z0-9_-]{1,40}$")
    integration_type: Literal["nodejs", "python", "generic-otlp"] = "nodejs"


class CreateKeyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(default="Ingestion key", min_length=1, max_length=120)


def _store(request: Request) -> SqlIntegrationStore:
    return request.app.state.integrations


def _sdk_config(
    *,
    base_endpoint: str,
    service_name: str,
    environment: str,
    integration_type: str,
    api_key_value: str | None = None,
) -> dict[str, Any]:
    endpoint = base_endpoint.rstrip("/")
    key_placeholder = api_key_value or "<PROHORI_API_KEY>"
    env_vars = {
        "PROHORI_OTLP_ENDPOINT": endpoint,
        "PROHORI_API_KEY": key_placeholder,
        "OTEL_SERVICE_NAME": service_name,
        "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
        "OTEL_EXPORTER_OTLP_HEADERS": f"Authorization=Bearer {key_placeholder}",
        "OTEL_RESOURCE_ATTRIBUTES": f"deployment.environment.name={environment}",
    }
    if integration_type == "python":
        snippet = (
            "pip install opentelemetry-distro opentelemetry-exporter-otlp-proto-http\n"
            "opentelemetry-bootstrap -a install\n"
            f'PROHORI_OTLP_ENDPOINT="{endpoint}"\n'
            f'PROHORI_API_KEY="{key_placeholder}"\n'
            f'OTEL_SERVICE_NAME="{service_name}"\n'
            'OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"\n'
            f'OTEL_EXPORTER_OTLP_ENDPOINT="{endpoint}"\n'
            f'OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer {key_placeholder}"\n'
            f'OTEL_RESOURCE_ATTRIBUTES="deployment.environment.name={environment}"\n'
            "opentelemetry-instrument uvicorn app:app --port 3001"
        )
    elif integration_type == "generic-otlp":
        snippet = (
            f"PROHORI_OTLP_ENDPOINT={endpoint}\n"
            f"PROHORI_API_KEY={key_placeholder}\n"
            f"OTEL_SERVICE_NAME={service_name}\n"
            "OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf\n"
            f"OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer {key_placeholder}\n"
            f"OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name={environment}"
        )
    else:
        snippet = (
            f'$env:PROHORI_OTLP_ENDPOINT="{endpoint}"\n'
            f'$env:PROHORI_API_KEY="{key_placeholder}"\n'
            f'$env:OTEL_SERVICE_NAME="{service_name}"\n'
            '$env:OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"\n'
            f'$env:OTEL_EXPORTER_OTLP_HEADERS="Authorization=Bearer {key_placeholder}"\n'
            f'$env:DEPLOYMENT_ENVIRONMENT="{environment}"\n'
            "node server.js"
        )
    return {
        "protocol": "http/protobuf",
        "base_endpoint": endpoint,
        "signals": {
            "metrics": f"{endpoint}/v1/metrics",
            "logs": f"{endpoint}/v1/logs",
            "traces": f"{endpoint}/v1/traces",
        },
        "env": env_vars,
        "snippet": snippet,
    }


def _decompress_gzip_bounded(payload: bytes, limit: int = MAX_DECOMPRESSED_BYTES) -> bytes:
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
        from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import (
            ExportLogsServiceRequest,
        )

        message = ExportLogsServiceRequest()
    else:
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
            ExportTraceServiceRequest,
        )

        message = ExportTraceServiceRequest()
    message.ParseFromString(raw)
    return MessageToDict(message, preserving_proto_field_name=False)


def _encode_otlp(signal: str, payload: dict[str, Any]) -> bytes:
    from google.protobuf.json_format import ParseDict

    if signal == "metrics":
        from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import (
            ExportMetricsServiceRequest,
        )

        message = ExportMetricsServiceRequest()
    elif signal == "logs":
        from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import (
            ExportLogsServiceRequest,
        )

        message = ExportLogsServiceRequest()
    else:
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
            ExportTraceServiceRequest,
        )

        message = ExportTraceServiceRequest()
    ParseDict(payload, message, ignore_unknown_fields=False)
    return message.SerializeToString()


def _otlp_response(signal: str, content_type: str) -> Response:
    if content_type.startswith("application/json"):
        return Response(content="{}", media_type="application/json")
    if signal == "metrics":
        from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import (
            ExportMetricsServiceResponse,
        )

        body = ExportMetricsServiceResponse().SerializeToString()
    elif signal == "logs":
        from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import (
            ExportLogsServiceResponse,
        )

        body = ExportLogsServiceResponse().SerializeToString()
    else:
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
            ExportTraceServiceResponse,
        )

        body = ExportTraceServiceResponse().SerializeToString()
    return Response(content=body, media_type="application/x-protobuf")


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
        raise HTTPException(503, "Telemetry Collector unavailable") from exc


@router.get("/api/v1/integrations")
async def list_integrations(request: Request) -> dict[str, Any]:
    endpoint = request.app.state.settings.public_ingestion_url.rstrip("/")
    items = await _store(request).list_applications(datetime.now(UTC))
    return {
        "items": items,
        "ingestion_endpoint": endpoint,
        "signals": {
            "metrics": f"{endpoint}/v1/metrics",
            "logs": f"{endpoint}/v1/logs",
            "traces": f"{endpoint}/v1/traces",
        },
    }


@router.post("/api/v1/integrations", status_code=201)
async def connect_application(
    request: Request,
    payload: ConnectApplicationInput,
    _key: Key,
    token: Token = None,
) -> dict[str, Any]:
    demo_actor(request, token)
    settings = request.app.state.settings
    created = await _store(request).create_application(
        name=payload.name,
        service_name=payload.service_name,
        environment=payload.environment,
        integration_type=payload.integration_type,
        slo_target=settings.integration_default_slo_target,
        latency_threshold_ms=settings.integration_default_latency_threshold_ms,
        error_rate_alert_threshold=settings.integration_default_error_rate_alert_threshold,
        now=datetime.now(UTC),
    )
    app = created["application"]
    sdk_config = _sdk_config(
        base_endpoint=settings.public_ingestion_url,
        service_name=app["service_name"],
        environment=app["environment"],
        integration_type=app["integration_type"],
        api_key_value=created["secret"],
    )
    return {
        "application": app,
        "api_key": created["api_key"],
        "secret": created["secret"],
        "ingestion": sdk_config["signals"],
        "sdk_config": sdk_config,
    }


@router.get("/api/v1/integrations/{app_id}")
async def get_integration(request: Request, app_id: str) -> dict[str, Any]:
    app = await _store(request).get_application(app_id, datetime.now(UTC))
    if app is None:
        raise HTTPException(404, "Connected application not found")
    sdk_config = _sdk_config(
        base_endpoint=request.app.state.settings.public_ingestion_url,
        service_name=app["service_name"],
        environment=app["environment"],
        integration_type=app["integration_type"],
        api_key_value=None,
    )
    return {
        "application": app,
        "ingestion": sdk_config["signals"],
        "sdk_config": sdk_config,
    }


@router.post("/api/v1/integrations/{app_id}/keys", status_code=201)
async def create_integration_key(
    request: Request,
    app_id: str,
    payload: CreateKeyInput,
    _key: Key,
    token: Token = None,
) -> dict[str, Any]:
    demo_actor(request, token)
    try:
        return await _store(request).create_key(app_id, payload.name, datetime.now(UTC))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/api/v1/integrations/{app_id}/keys/{key_id}/revoke")
async def revoke_integration_key(
    request: Request,
    app_id: str,
    key_id: str,
    _key: Key,
    token: Token = None,
) -> dict[str, Any]:
    demo_actor(request, token)
    try:
        return {"api_key": await _store(request).revoke_key(app_id, key_id, datetime.now(UTC))}
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/api/v1/integrations/{app_id}/keys/{key_id}/regenerate")
async def regenerate_integration_key(
    request: Request,
    app_id: str,
    key_id: str,
    _key: Key,
    token: Token = None,
) -> dict[str, Any]:
    demo_actor(request, token)
    try:
        return await _store(request).regenerate_key(app_id, key_id, datetime.now(UTC))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/api/v1/integrations/{app_id}/disable")
async def disable_integration(
    request: Request, app_id: str, _key: Key, token: Token = None
) -> dict[str, Any]:
    demo_actor(request, token)
    try:
        return {
            "application": await _store(request).set_disabled(
                app_id, disabled=True, now=datetime.now(UTC)
            )
        }
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/api/v1/integrations/{app_id}/enable")
async def enable_integration(
    request: Request, app_id: str, _key: Key, token: Token = None
) -> dict[str, Any]:
    demo_actor(request, token)
    try:
        return {
            "application": await _store(request).set_disabled(
                app_id, disabled=False, now=datetime.now(UTC)
            )
        }
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/api/v1/integrations/{app_id}/verify-recovery")
async def verify_integration_recovery(
    request: Request, app_id: str, _key: Key, token: Token = None
) -> dict[str, Any]:
    demo_actor(request, token)
    now = datetime.now(UTC)
    app = await _store(request).get_application(app_id, now)
    if app is None:
        raise HTTPException(404, "Connected application not found")
    service_id = app.get("canonical_service_id")
    if not service_id:
        raise HTTPException(409, "No telemetry has been received for this application yet")
    evaluation = await request.app.state.reliability.evaluate_configured(
        service_id, end=now, dry_run=False
    )
    return await _store(request).assess_recovery(app_id=app_id, evaluation=evaluation, now=now)


@router.post("/v1/{signal}")
async def ingest_otlp(
    request: Request,
    signal: Literal["metrics", "logs", "traces"],
    authorization: Annotated[str | None, Header()] = None,
    content_encoding: Annotated[str | None, Header()] = None,
) -> Response:
    compressed = await request.body()
    if len(compressed) > MAX_COMPRESSED_BYTES:
        raise HTTPException(413, "Compressed OTLP payload exceeds 1 MiB")
    encoding = (content_encoding or "").lower()
    if encoding and encoding not in {"gzip", "identity"}:
        raise HTTPException(415, "Unsupported Content-Encoding")
    raw = _decompress_gzip_bounded(compressed) if encoding == "gzip" else compressed
    if len(raw) > MAX_DECOMPRESSED_BYTES:
        raise HTTPException(413, "Decompressed OTLP payload exceeds 4 MiB")

    token = (
        authorization[7:].strip() if authorization and authorization.startswith("Bearer ") else None
    )
    now = datetime.now(UTC)
    try:
        scope = await _store(request).authenticate_ingestion_key(token, now)
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Integration store unavailable") from exc
    if scope is None:
        raise HTTPException(
            401,
            "Invalid or revoked ingestion key",
            headers={"WWW-Authenticate": "Bearer"},
        )

    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    try:
        decoded = _decode_otlp(signal, raw, content_type)
        scoped_payload, raw_service, canonical_id, record_count = prepare_scoped_otlp(
            signal, decoded, scope
        )
        forwarded_body = _encode_otlp(signal, scoped_payload)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(400, f"Malformed OTLP {signal} payload") from exc

    await _forward_to_collector(request, signal, forwarded_body)

    metric_extractor = None
    if signal == "metrics":
        metric_extractor = lambda cursors: extract_http_metric_observations(  # noqa: E731
            decoded,
            application_id=scope["application_id"],
            canonical_service_id=canonical_id,
            cursors=cursors,
            now=now,
        )

    await _store(request).record_telemetry_ingestion(
        scope=scope,
        signal=signal,
        raw_service_name=raw_service,
        canonical_service_id=canonical_id,
        now=now,
        metric_extractor=metric_extractor,
        record_count=record_count,
    )
    return _otlp_response(signal, content_type)
