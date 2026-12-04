"""Application tracing boundary and portable W3C context for durable jobs."""

import asyncio
import re
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from secrets import token_hex

Attribute = str | int | bool
_ATTRIBUTES = {
    "http.request.method",
    "http.response.status_code",
    "http.route",
    "gen_ai.operation.name",
    "gen_ai.provider.name",
    "gen_ai.request.model",
    "gen_ai.response.model",
    "gen_ai.usage.input_tokens",
    "gen_ai.usage.output_tokens",
    "prohori.stage",
    "prohori.incident_id",
    "prohori.evaluation_id",
    "prohori.investigation_id",
    "prohori.session_id",
    "prohori.saga_id",
    "prohori.proposal_id",
    "prohori.replay_id",
    "prohori.evidence_count",
    "prohori.policy_version",
    "prohori.provenance",
    "prohori.service",
    "prohori.decision",
    "prohori.guards",
    "prohori.phase",
    "prohori.step",
    "prohori.status",
    "prohori.reason",
    "prohori.tool",
    "prohori.tool_authorized",
    "prohori.tool_execution",
    "prohori.estimated_input_tokens",
    "prohori.provider",
    "prohori.fallback",
    "prohori.retry",
    "prohori.hold_seconds",
    "prohori.coverage_seconds",
    "prohori.cause_removed",
    "prohori.symptoms_resolved",
    "prohori.revision",
    "prohori.guard_count",
    "prohori.candidate_count",
}
_TRACEPARENT = re.compile(
    r"([\da-f]{2})-([\da-f]{32})-([\da-f]{16})-([\da-f]{2})(?:-(.+))?", re.ASCII
)
_CODE = re.compile(r"[a-zA-Z0-9_.:/{}|,-]{1,400}")


def safe_attributes(attributes: dict[str, Attribute | None]) -> dict[str, Attribute]:
    return {
        key: value
        for key, value in attributes.items()
        if key in _ATTRIBUTES
        and (isinstance(value, (bool, int)) or (isinstance(value, str) and _CODE.fullmatch(value)))
    }


@dataclass(frozen=True, slots=True)
class TraceContext:
    trace_id: str
    span_id: str
    flags: int = 0

    @classmethod
    def extract(cls, value: str | None) -> "TraceContext | None":
        if not isinstance(value, str) or len(value) > 256:
            return None
        match = _TRACEPARENT.fullmatch(value)
        if match:
            version, trace, span, flags, extra = match.groups()
            if (
                version != "ff"
                and not (version == "00" and extra)
                and int(trace, 16)
                and int(span, 16)
            ):
                return cls(trace, span, int(flags, 16))
        return None

    @property
    def carrier(self) -> str:
        return f"00-{self.trace_id}-{self.span_id}-{self.flags:02x}"


@dataclass(slots=True)
class Span:
    name: str
    kind: int
    context: TraceContext | None = None
    parent: TraceContext | None = None
    links: tuple[TraceContext, ...] = ()
    attributes: dict[str, Attribute] = field(default_factory=dict)
    outcome: str = "ok"
    error: bool = False
    started_ns: int = 0
    ended_ns: int = 0

    def set(self, **attributes: Attribute | None) -> None:
        self.attributes.update(safe_attributes(attributes))

    def finish(self, outcome: str, *, error: bool = False, reason: str | None = None) -> None:
        self.outcome, self.error = outcome, error
        self.set(**{"prohori.reason": reason})

    def link(self, carrier: str | None) -> None:
        link = TraceContext.extract(carrier)
        if link and link not in self.links and len(self.links) < 4:
            self.links = (*self.links, link)


_Sink = Callable[[tuple[Span, ...]], None]
_sink: ContextVar[_Sink | None] = ContextVar("trace_sink", default=None)
_current: ContextVar[tuple[Span, list[Span]] | None] = ContextVar("trace_current", default=None)


@contextmanager
def tracing(sink: _Sink) -> Iterator[None]:
    token = _sink.set(sink)
    try:
        yield
    finally:
        _sink.reset(token)


def trace_parent() -> str | None:
    active = _current.get()
    return active[0].context.carrier if active and active[0].context else None


def trace_id() -> str | None:
    active = _current.get()
    return active[0].context.trace_id if active and active[0].context else None


@contextmanager
def trace_span(
    name: str,
    *,
    kind: int = 1,
    parent: TraceContext | None = None,
    new_trace: bool = False,
    links: tuple[str | None, ...] = (),
    attributes: dict[str, Attribute | None] | None = None,
    expected: tuple[type[Exception], ...] = (),
) -> Iterator[Span]:
    """Export completed synchronous trees together. Durable consumers start linked roots."""
    span = Span(name, kind)
    sink = _sink.get()
    if sink is None:
        yield span
        return
    active = None if new_trace or parent else _current.get()
    span.parent = parent or (active[0].context if active else None)
    span.context = TraceContext(
        span.parent.trace_id if span.parent else token_hex(16),
        token_hex(8),
        span.parent.flags if span.parent else 0,
    )
    span.attributes.update(safe_attributes(attributes or {}))
    for link in links:
        span.link(link)
    completed = active[1] if active else []
    token = _current.set((span, completed))
    span.started_ns = time.time_ns()
    began = time.monotonic_ns()
    try:
        yield span
    except asyncio.CancelledError:
        span.finish("cancelled")
        raise
    except Exception as exc:
        if span.outcome != "refused" and not span.error:
            refusal = isinstance(exc, expected)
            span.finish(
                "refused" if refusal else "error", error=not refusal, reason=type(exc).__name__
            )
        raise
    finally:
        _current.reset(token)
        span.ended_ns = span.started_ns + (time.monotonic_ns() - began)
        if not active or len(completed) < 63:
            completed.append(span)
        if not active:
            sink(tuple(completed))
