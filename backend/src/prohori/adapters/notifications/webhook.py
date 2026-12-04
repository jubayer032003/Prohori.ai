"""Allowlisted webhook notification adapter with redaction and failure classification."""

from __future__ import annotations

import ipaddress
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from prohori.domain.entities.models import DomainEvent
from prohori.domain.ports.contracts import Notification

_SENSITIVE_KEY = re.compile(
    r"password|secret|token|api[_-]?key|credential|private[_-]?key|authorization", re.I
)
_SENSITIVE_VAL = re.compile(
    r"(?:bearer\s+\S+|(?:sk-|ghp_|github_pat_|xoxb-)[A-Za-z0-9_-]{8,}"
    r"|(?:postgres(?:ql)?|https?)://[^/\s:@]+:[^@\s/]+@)",
    re.I,
)


def _redact(value: Any, depth: int = 0) -> Any:
    if depth >= 8:
        return "[depth limit]"
    if isinstance(value, dict):
        return {
            str(k): ("[redacted]" if _SENSITIVE_KEY.search(str(k)) else _redact(v, depth + 1))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(v, depth + 1) for v in value]
    if isinstance(value, str):
        return _SENSITIVE_VAL.sub("[redacted]", value[:1024])
    return value


def _is_loopback(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_webhook_url(url: str, allowed_hosts: tuple[str, ...]) -> str:
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    allowlist = {h.strip().lower() for h in allowed_hosts if h.strip()}
    if not host or host not in allowlist:
        raise ValueError("Webhook destination host is not in allowlist")
    if parsed.username or parsed.password:
        raise ValueError("Webhook URL must not embed credentials")
    if parsed.scheme == "http" and _is_loopback(host):
        return cleaned
    if parsed.scheme != "https":
        raise ValueError("External webhook destination must use HTTPS")
    return cleaned


class WebhookDeliveryError(RuntimeError):
    """Notification delivery failure with retryability classification."""

    def __init__(self, message: str, *, retryable: bool, status_code: int | None = None) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code


class WebhookNotificationAdapter:
    """Redacted JSON webhook delivery adapter implementing domain Notification."""

    def __init__(
        self,
        url: str,
        allowed_hosts: tuple[str, ...],
        *,
        timeout_seconds: float = 3.0,
        bearer_token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.url = validate_webhook_url(url, allowed_hosts)
        self.timeout_seconds = timeout_seconds
        self.bearer_token = bearer_token
        self.transport = transport

    def build_payload(self, event: DomainEvent) -> dict[str, Any]:
        return {
            "notification_id": event.id,
            "event_type": event.event_type,
            "incident_id": event.aggregate_id,
            "correlation_id": event.correlation_id,
            "occurred_at": event.occurred_at.isoformat(),
            "payload": _redact(event.payload),
        }

    async def publish(self, event: DomainEvent) -> None:
        headers = {
            "Content-Type": "application/json",
            "Idempotency-Key": event.id,
        }
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        body = self.build_payload(event)
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds, transport=self.transport, trust_env=False
            ) as client:
                response = await client.post(self.url, json=body, headers=headers)
        except httpx.TimeoutException as exc:
            raise WebhookDeliveryError("webhook_timeout", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise WebhookDeliveryError(
                f"webhook_transport_error:{type(exc).__name__}", retryable=True
            ) from exc
        if 200 <= response.status_code < 300:
            return
        retryable = response.status_code == 429 or response.status_code >= 500
        raise WebhookDeliveryError(
            f"webhook_http_{response.status_code}",
            retryable=retryable,
            status_code=response.status_code,
        )


class CompositeNotification:
    """Always delivers to local inbox and optionally relays to an allowlisted webhook."""

    def __init__(self, primary: Notification, secondary: Notification | None = None) -> None:
        self.primary = primary
        self.secondary = secondary

    async def publish(self, event: DomainEvent) -> None:
        await self.primary.publish(event)
        if self.secondary is not None:
            await self.secondary.publish(event)
