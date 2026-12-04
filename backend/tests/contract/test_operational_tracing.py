import httpx
import pytest

from prohori.adapters.telemetry.client import TelemetryGateway
from prohori.adapters.telemetry.operational import OperationalTelemetry
from prohori.application.tracing import TraceContext, trace_id, trace_parent, trace_span, tracing
from prohori.config import Settings


def test_sync_tree_and_durable_link_keep_distinct_context_and_only_safe_fields():
    batch = []
    trace = "11" * 16
    original = TraceContext.extract(f"00-{trace}-{'22' * 8}-01")
    assert original and TraceContext.extract(f"00-{'0' * 32}-{'22' * 8}-01") is None
    assert TraceContext.extract(f"00-{trace}-{'22' * 8}-01-extra") is None
    with tracing(batch.extend):
        with trace_span("request", parent=original) as server:
            with trace_span(
                "pipeline.observe",
                attributes={
                    "prohori.stage": "observe",
                    "secret": "test-credential",
                    "gen_ai.input.messages": "private instructions",
                    "prohori.evidence_count": 4,
                },
            ) as evaluate:
                carrier = trace_parent()
                assert trace_id() == trace
            assert not batch
        assert evaluate.parent == server.context
        with trace_span("pipeline.correlate", new_trace=True, links=(carrier,)) as correlate:
            assert trace_id() != trace
            assert correlate.links == (evaluate.context,)
            correlate.finish("insufficient_evidence")
        with pytest.raises(RuntimeError, match="private failure"), trace_span("pipeline.collect"):
            raise RuntimeError("private failure")
    assert trace_id() is None
    assert batch[-1].error and batch[-1].attributes["prohori.reason"] == "RuntimeError"
    otlp, _ = OperationalTelemetry("http://local", "prohori-test", "instance").encode(batch)
    assert otlp[0]["parentSpanId"] == server.context.span_id
    assert otlp[2]["links"][0]["traceId"] == trace
    assert otlp[2]["status"] == {"code": 1}
    assert "test-credential" not in str(otlp) and "private" not in str(otlp)


async def test_expected_exact_tempo_misses_do_not_open_shared_query_circuit(monkeypatch):
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            404 if "/api/traces/" in request.url.path else 200,
            json={"traces": []},
        )
    )
    client = httpx.AsyncClient

    def mocked_client(**kwargs):
        return client(transport=transport, **kwargs)

    monkeypatch.setattr("prohori.adapters.telemetry.client.httpx.AsyncClient", mocked_client)
    gateway = TelemetryGateway(Settings(_env_file=None))
    for _ in range(5):
        assert await gateway.trace_document("a" * 32) == {}
    assert all(guard.failures == 0 for guard in gateway.guards.values())
