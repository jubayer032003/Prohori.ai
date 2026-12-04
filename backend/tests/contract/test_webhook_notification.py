"""Contract tests for allowlisted webhook notification delivery, redaction, and errors."""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest

from prohori.adapters.notifications.webhook import (
    CompositeNotification,
    WebhookDeliveryError,
    WebhookNotificationAdapter,
    validate_webhook_url,
)
from prohori.domain.entities.models import DomainEvent


def _event(payload: dict) -> DomainEvent:
    return DomainEvent(
        id="evt-notif-1",
        event_type="incident.detected",
        aggregate_id="inc-1",
        aggregate_version=1,
        occurred_at=datetime(2026, 12, 5, 0, 0, tzinfo=UTC),
        correlation_id="eval-1",
        causation_id=None,
        payload=payload,
    )


def test_webhook_allowlist_and_scheme_validation() -> None:
    with pytest.raises(ValueError, match="allowlist"):
        validate_webhook_url("https://evil.example.com/hook", ("hooks.slack.com",))
    with pytest.raises(ValueError, match="HTTPS"):
        validate_webhook_url("http://hooks.slack.com/hook", ("hooks.slack.com",))
    with pytest.raises(ValueError, match="credentials"):
        validate_webhook_url("https://user:pass@hooks.slack.com/hook", ("hooks.slack.com",))
    assert (
        validate_webhook_url("https://hooks.slack.com/services/T/B/X", ("hooks.slack.com",))
        == "https://hooks.slack.com/services/T/B/X"
    )
    assert (
        validate_webhook_url("http://127.0.0.1:9999/hook", ("127.0.0.1",))
        == "http://127.0.0.1:9999/hook"
    )


@pytest.mark.asyncio
async def test_real_loopback_webhook_delivery_redacts_secrets_and_sends_idempotency_key() -> None:
    received: list[tuple[dict, str | None]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            received.append((json.loads(raw), self.headers.get("Idempotency-Key")))
            self.send_response(202)
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            return None

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        adapter = WebhookNotificationAdapter(
            f"http://127.0.0.1:{port}/alerts",
            allowed_hosts=("127.0.0.1",),
        )
        recorded_local: list[str] = []

        class StubInbox:
            async def publish(self, event: DomainEvent) -> None:
                recorded_local.append(event.id)

        comp = CompositeNotification(StubInbox(), adapter)
        ev = _event(
            {
                "severity": "SEV-1",
                "api_key": "gsk_supersecretvalue123456",
                "msg": "postgres://prohori:secretpw@db:5432/prohori failed",
            }
        )
        await comp.publish(ev)
        assert recorded_local == ["evt-notif-1"]
        assert len(received) == 1
        body, idem = received[0]
        assert idem == "evt-notif-1"
        assert body["payload"]["api_key"] == "[redacted]"
        assert "secretpw" not in json.dumps(body)
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.asyncio
async def test_webhook_classifies_retryable_vs_terminal_errors() -> None:
    def err_503(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="busy")

    def err_400(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="bad payload")

    a503 = WebhookNotificationAdapter(
        "https://hooks.slack.com/x",
        ("hooks.slack.com",),
        transport=httpx.MockTransport(err_503),
    )
    with pytest.raises(WebhookDeliveryError) as e503:
        await a503.publish(_event({"severity": "SEV-1"}))
    assert e503.value.retryable is True

    a400 = WebhookNotificationAdapter(
        "https://hooks.slack.com/x",
        ("hooks.slack.com",),
        transport=httpx.MockTransport(err_400),
    )
    with pytest.raises(WebhookDeliveryError) as e400:
        await a400.publish(_event({"severity": "SEV-1"}))
    assert e400.value.retryable is False
