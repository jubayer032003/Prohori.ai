"""Independent FastAPI reference application exporting OTLP/HTTP protobuf signals to PROHORI.AI."""

from __future__ import annotations

import asyncio
import logging
import os
import time
import traceback
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import unquote

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import SpanKind, Status, StatusCode

SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "python-fastapi-reference")
SERVICE_VERSION = os.getenv("OTEL_SERVICE_VERSION", "1.0.0")
ENVIRONMENT = os.getenv("DEPLOYMENT_ENVIRONMENT") or os.getenv("OTEL_ENVIRONMENT") or "development"
OTLP_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:8000").rstrip("/")
METRIC_EXPORT_INTERVAL_MS = int(os.getenv("OTEL_METRIC_EXPORT_INTERVAL", "5000"))

ITEMS_CATALOG: list[dict[str, Any]] = [
    {
        "id": "item-tea-01",
        "sku": "SYL-TEA-500G",
        "name": "Sylhet Single-Estate Black Tea",
        "price_bdt": 480,
        "in_stock": True,
    },
    {
        "id": "item-hon-02",
        "sku": "SUN-HONEY-250G",
        "name": "Sundarbans Mangrove Honey",
        "price_bdt": 650,
        "in_stock": True,
    },
    {
        "id": "item-jam-03",
        "sku": "DHK-JAMDANI-01",
        "name": "Dhakai Jamdani Pocket Square",
        "price_bdt": 1250,
        "in_stock": True,
    },
]


def _parse_otlp_headers() -> dict[str, str]:
    headers: dict[str, str] = {}
    raw_headers = os.getenv("OTEL_EXPORTER_OTLP_HEADERS", "").strip()
    if raw_headers:
        for pair in raw_headers.split(","):
            if "=" not in pair:
                continue
            key, value = pair.split("=", 1)
            k = unquote(key.strip())
            v = unquote(value.strip())
            if k:
                headers[k] = v

    api_key = os.getenv("PROHORI_API_KEY", "").strip()
    if api_key and not any(k.lower() == "authorization" for k in headers):
        headers["Authorization"] = f"Bearer {api_key}"

    return headers


def _setup_telemetry() -> tuple[TracerProvider, MeterProvider, LoggerProvider]:
    headers = _parse_otlp_headers()
    resource = Resource.create(
        {
            "service.name": SERVICE_NAME,
            "service.version": SERVICE_VERSION,
            "service.instance.id": os.getenv("HOSTNAME", f"fastapi-{os.getpid()}"),
            "deployment.environment": ENVIRONMENT,
            "deployment.environment.name": ENVIRONMENT,
            "telemetry.sdk.language": "python",
        }
    )

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(
                endpoint=f"{OTLP_ENDPOINT}/v1/traces",
                headers=headers or None,
            )
        )
    )
    trace.set_tracer_provider(tracer_provider)

    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(
            endpoint=f"{OTLP_ENDPOINT}/v1/metrics",
            headers=headers or None,
        ),
        export_interval_millis=METRIC_EXPORT_INTERVAL_MS,
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(
            OTLPLogExporter(
                endpoint=f"{OTLP_ENDPOINT}/v1/logs",
                headers=headers or None,
            )
        )
    )
    set_logger_provider(logger_provider)

    otel_handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
    app_logger = logging.getLogger("python_fastapi_reference")
    app_logger.setLevel(logging.INFO)
    app_logger.addHandler(otel_handler)

    if not headers:
        logging.getLogger("uvicorn.error").warning(
            "No OTEL_EXPORTER_OTLP_HEADERS or PROHORI_API_KEY set; OTLP gateway requests will be unauthenticated."
        )

    return tracer_provider, meter_provider, logger_provider


tracer_provider, meter_provider, logger_provider = _setup_telemetry()
tracer = trace.get_tracer(__name__, SERVICE_VERSION)
meter = metrics.get_meter(__name__, SERVICE_VERSION)
logger = logging.getLogger("python_fastapi_reference")

REQUEST_COUNTER = meter.create_counter(
    name="http.server.requests",
    unit="1",
    description="Total HTTP requests served by the FastAPI reference app.",
)
REQUEST_DURATION = meter.create_histogram(
    name="http.server.duration",
    unit="ms",
    description="HTTP request latency in milliseconds.",
)


def _trace_ids() -> dict[str, str]:
    span = trace.get_current_span()
    ctx = span.get_span_context()
    if ctx and ctx.is_valid:
        return {
            "trace_id": format(ctx.trace_id, "032x"),
            "span_id": format(ctx.span_id, "016x"),
        }
    return {"trace_id": "", "span_id": ""}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info(
        "FastAPI reference service started",
        extra={"service.name": SERVICE_NAME, "deployment.environment": ENVIRONMENT},
    )
    yield
    tracer_provider.shutdown()
    meter_provider.shutdown()
    logger_provider.shutdown()


app = FastAPI(
    title="PROHORI.AI FastAPI Reference Example",
    version=SERVICE_VERSION,
    lifespan=lifespan,
)
FastAPIInstrumentor.instrument_app(app)


@app.middleware("http")
async def record_http_metrics(request: Request, call_next):
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        route_obj = request.scope.get("route")
        route_path = getattr(route_obj, "path", request.url.path)
        attrs = {
            "http.request.method": request.method,
            "http.route": route_path,
            "http.response.status_code": status_code,
        }
        REQUEST_COUNTER.add(1, attrs)
        REQUEST_DURATION.record(elapsed_ms, attrs)


@app.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "environment": ENVIRONMENT,
    }


@app.get("/items")
async def list_items() -> dict[str, Any]:
    with tracer.start_as_current_span(
        "inventory.fetch",
        kind=SpanKind.CLIENT,
        attributes={
            "db.system": "postgresql",
            "peer.service": "inventory-db",
            "http.route": "/items",
        },
    ) as child_span:
        await asyncio.sleep(0.025)
        child_span.set_attribute("inventory.item_count", len(ITEMS_CATALOG))

    ids = _trace_ids()
    logger.info(
        "Fetched catalog items",
        extra={
            "http.route": "/items",
            "item_count": len(ITEMS_CATALOG),
            "trace_id": ids["trace_id"],
            "span_id": ids["span_id"],
        },
    )
    return {"items": ITEMS_CATALOG, "count": len(ITEMS_CATALOG), **ids}


@app.get("/error")
async def trigger_error() -> JSONResponse:
    ids = _trace_ids()
    try:
        with tracer.start_as_current_span(
            "billing.calculate",
            kind=SpanKind.INTERNAL,
            attributes={"http.route": "/error", "operation": "reconcile_ledger"},
        ) as child_span:
            try:
                raise RuntimeError("Invoice ledger rounding mismatch for batch_id=4812")
            except RuntimeError as exc:
                child_span.record_exception(exc)
                child_span.set_status(Status(StatusCode.ERROR, str(exc)))
                raise
    except RuntimeError as exc:
        stack = traceback.format_exc()
        parent_span = trace.get_current_span()
        parent_span.record_exception(exc)
        parent_span.set_status(Status(StatusCode.ERROR, str(exc)))
        parent_span.set_attribute("http.response.status_code", 500)

        logger.error(
            "Unhandled error in /error endpoint",
            extra={
                "http.route": "/error",
                "http.response.status_code": 500,
                "exception.type": type(exc).__name__,
                "exception.message": str(exc),
                "exception.stacktrace": stack[:1000],
                "trace_id": ids["trace_id"],
                "span_id": ids["span_id"],
            },
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": type(exc).__name__,
                "message": str(exc),
                **ids,
            },
        )


@app.get("/slow")
async def slow_endpoint() -> dict[str, Any]:
    started = time.perf_counter()
    with tracer.start_as_current_span(
        "catalog-db.query",
        kind=SpanKind.CLIENT,
        attributes={
            "db.system": "postgresql",
            "peer.service": "catalog-db",
            "http.route": "/slow",
        },
    ) as child_span:
        await asyncio.sleep(1.35)
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        child_span.set_attribute("db.duration_ms", duration_ms)

    ids = _trace_ids()
    logger.warning(
        "Slow downstream catalog query observed",
        extra={
            "http.route": "/slow",
            "duration_ms": duration_ms,
            "peer.service": "catalog-db",
            "trace_id": ids["trace_id"],
            "span_id": ids["span_id"],
        },
    )
    return {
        "status": "ok",
        "slow": True,
        "duration_ms": duration_ms,
        **ids,
    }
