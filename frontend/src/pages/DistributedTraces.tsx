import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { Drawer } from "../components/ui/Drawer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import type { OperationalTrace } from "../types/api";

type SpanItem = OperationalTrace["spans"][number];

function nanoToMs(ns: number): string {
  const ms = ns / 1_000_000;
  return ms < 1 ? `${(ns / 1_000).toFixed(0)} µs` : `${ms.toFixed(1)} ms`;
}

export function DistributedTraces({ initialTraceId }: { initialTraceId?: string | null }) {
  const [inputTrace, setInputTrace] = useState(initialTraceId ?? "");
  const [activeTraceId, setActiveTraceId] = useState(initialTraceId ?? "");
  const [selectedSpan, setSelectedSpan] = useState<SpanItem | null>(null);

  useEffect(() => {
    if (initialTraceId) {
      setInputTrace(initialTraceId);
      setActiveTraceId(initialTraceId);
      setSelectedSpan(null);
    }
  }, [initialTraceId]);

  const runs = useQuery({ queryKey: ["scenario-lab-runs"], queryFn: api.scenarioLabRuns });
  const sagas = useQuery({ queryKey: ["remediation-sagas"], queryFn: api.remediationSagas });
  const safety = useQuery({ queryKey: ["safety-evaluations"], queryFn: api.safetyEvaluations });

  const recentTraceCandidates = useMemo(() => {
    const out: Array<{ id: string; source: string }> = [];
    const seen = new Set<string>();
    const add = (id: string | undefined, source: string) => {
      if (id && /^[0-9a-f]{32}$/.test(id) && !seen.has(id)) {
        seen.add(id);
        out.push({ id, source });
      }
    };
    (sagas.data ?? []).forEach((s) => add(s.trace_id, `Saga ${s.id.slice(-6)}`));
    (safety.data ?? []).forEach((s) => add(s.trace_id, `Safety ${s.id.slice(-6)}`));
    (runs.data ?? []).forEach((r) => {
      // ScenarioRunSummary doesn't carry trace_id directly; we check sagas/safety first.
      void r;
    });
    return out.slice(0, 12);
  }, [sagas.data, safety.data, runs.data]);

  const effectiveId = activeTraceId || recentTraceCandidates[0]?.id || "";
  const validHex = /^[0-9a-f]{32}$/.test(effectiveId);

  const traceQuery = useQuery<OperationalTrace>({
    queryKey: ["operational-trace", effectiveId],
    queryFn: () => api.operationalTrace(effectiveId),
    enabled: validHex,
    retry: false,
  });

  const waterfall = useMemo(() => {
    const spans = traceQuery.data?.spans ?? [];
    if (!spans.length) return [];
    const starts = spans.map((s) => Number(BigInt(s.start_unix_nano)));
    const ends = spans.map((s, idx) => (starts[idx] ?? 0) + s.duration_ns);
    const minStart = Math.min(...starts);
    const maxEnd = Math.max(...ends);
    const total = Math.max(1, maxEnd - minStart);

    // Build parent-child depth map
    const byId = new Map(spans.map((s) => [s.span_id, s]));
    const depthCache = new Map<string, number>();
    const getDepth = (span: SpanItem): number => {
      if (depthCache.has(span.span_id)) return depthCache.get(span.span_id)!;
      if (!span.parent_span_id || !byId.has(span.parent_span_id)) {
        depthCache.set(span.span_id, 0);
        return 0;
      }
      const d = Math.min(8, getDepth(byId.get(span.parent_span_id)!) + 1);
      depthCache.set(span.span_id, d);
      return d;
    };

    return [...spans]
      .sort((a, b) => Number(BigInt(a.start_unix_nano) - BigInt(b.start_unix_nano)))
      .map((s) => {
        const start = Number(BigInt(s.start_unix_nano));
        const leftPct = Math.max(0, Math.min(98, ((start - minStart) / total) * 100));
        const widthPct = Math.max(1.2, Math.min(100 - leftPct, (s.duration_ns / total) * 100));
        return {
          span: s,
          depth: getDepth(s),
          leftPct,
          widthPct,
        };
      });
  }, [traceQuery.data]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Distributed Trace Waterfall Explorer"
        subtitle="Query live OpenTelemetry Collector -> Tempo traces across API replicas and worker stages. Parent-child spans and asynchronous W3C span links stay distinct."
      />

      {/* Trace Lookup & Quick Picks */}
      <Panel dense title="Trace Query">
        <div className="space-y-3 text-xs">
          <form
            className="flex flex-wrap items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              setActiveTraceId(inputTrace.trim().toLowerCase());
            }}
          >
            <label className="relative flex flex-1 min-w-[260px] items-center">
              <Search className="pointer-events-none absolute left-2.5 size-3.5 text-ink-muted" />
              <input
                type="text"
                value={inputTrace}
                onChange={(e) => setInputTrace(e.target.value)}
                placeholder="Enter 32-hex trace ID (e.g. from Saga or Safety)…"
                className="w-full rounded-md border border-border-subtle bg-canvas py-1.5 pl-8 pr-3 font-mono text-xs text-ink-primary placeholder:text-ink-muted"
              />
            </label>
            <Button type="submit" variant="primary" size="sm">
              Load Waterfall
            </Button>
          </form>

          {recentTraceCandidates.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-ink-muted">Recent Traces:</span>
              {recentTraceCandidates.map((cand) => (
                <button
                  key={cand.id}
                  type="button"
                  onClick={() => {
                    setInputTrace(cand.id);
                    setActiveTraceId(cand.id);
                  }}
                  className={`rounded border px-2 py-0.5 font-mono text-[11px] ${
                    effectiveId === cand.id
                      ? "border-brand/50 bg-brand-soft text-brand"
                      : "border-border-subtle bg-surface-elevated text-ink-secondary hover:text-ink-primary"
                  }`}
                >
                  {cand.source} ({cand.id.slice(0, 8)}…)
                </button>
              ))}
            </div>
          )}
        </div>
      </Panel>

      {/* Waterfall */}
      <Panel
        dense
        title={effectiveId ? `Trace ${effectiveId}` : "Span Waterfall"}
        aside={traceQuery.data ? <IdBadge id={traceQuery.data.trace_id} keep={12} /> : undefined}
      >
        {!validHex ? (
          <EmptyState
            title="No 32-hex trace ID selected"
            description="Select one of the recent operational traces above or paste a valid 32-character hexadecimal trace ID."
          />
        ) : traceQuery.isPending ? (
          <SkeletonBlock rows={5} />
        ) : traceQuery.isError ? (
          <ErrorState
            error={traceQuery.error}
            onRetry={() => void traceQuery.refetch()}
            title="Trace lookup returned unavailable or sampled out"
          />
        ) : waterfall.length === 0 ? (
          <EmptyState title="No spans in trace" description="Tempo returned an empty span set for this trace ID." />
        ) : (
          <div className="space-y-3 text-xs">
            {traceQuery.data?.truncated && (
              <div className="rounded border border-amber-500/35 bg-amber-500/10 p-2 text-tone-warning">
                Bounded trace response truncated at configured span limit.
              </div>
            )}

            <div className="divide-y divide-border-subtle rounded-md border border-border-subtle">
              {waterfall.map(({ span, depth, leftPct, widthPct }) => (
                <button
                  key={span.span_id}
                  type="button"
                  onClick={() => setSelectedSpan(span)}
                  className="grid w-full grid-cols-1 gap-2 px-3 py-2 text-left hover:bg-surface-elevated md:grid-cols-[320px_1fr_90px] md:items-center"
                >
                  <div className="min-w-0 truncate" style={{ paddingLeft: `${depth * 14}px` }}>
                    <span className="font-mono text-[10px] text-ink-muted">{span.service} · </span>
                    <span className="font-mono font-medium text-ink-primary">{span.name}</span>
                  </div>

                  <div className="relative h-5 rounded bg-surface-secondary/70">
                    <div
                      className={`absolute top-1 h-3 rounded ${
                        span.outcome === "error" ? "bg-tone-danger" : "bg-brand"
                      }`}
                      style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                      title={`${span.name} · ${nanoToMs(span.duration_ns)}`}
                    />
                  </div>

                  <div className="flex items-center justify-end gap-1.5 font-mono text-[11px] text-ink-secondary">
                    <span>{nanoToMs(span.duration_ns)}</span>
                    {span.links.length > 0 && (
                      <span className="rounded bg-sky-500/15 px-1 text-[10px] text-tone-info">
                        +{span.links.length} link
                      </span>
                    )}
                  </div>
                </button>
              ))}
            </div>
          </div>
        )}
      </Panel>

      <Drawer
        open={Boolean(selectedSpan)}
        onClose={() => setSelectedSpan(null)}
        title={selectedSpan ? `Span: ${selectedSpan.name}` : "Span"}
        subtitle={selectedSpan ? `${selectedSpan.service} (${selectedSpan.instance}) · ${nanoToMs(selectedSpan.duration_ns)}` : undefined}
      >
        {selectedSpan && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <StatusPill status={selectedSpan.outcome} />
              <span className="font-mono text-ink-secondary">Span {selectedSpan.span_id}</span>
              {selectedSpan.parent_span_id && (
                <span className="font-mono text-ink-muted">Parent {selectedSpan.parent_span_id}</span>
              )}
            </div>

            {selectedSpan.links.length > 0 && (
              <div>
                <h3 className="mb-1.5 font-semibold text-ink-primary">Asynchronous Span Links</h3>
                <div className="space-y-1">
                  {selectedSpan.links.map((lnk) => (
                    <button
                      key={`${lnk.trace_id}-${lnk.span_id}`}
                      type="button"
                      onClick={() => {
                        setInputTrace(lnk.trace_id);
                        setActiveTraceId(lnk.trace_id);
                        setSelectedSpan(null);
                      }}
                      className="block rounded border border-border-subtle bg-surface-elevated px-2.5 py-1 font-mono text-brand hover:underline"
                    >
                      Linked trace {lnk.trace_id} (span {lnk.span_id}) ↗
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div>
              <h3 className="mb-1.5 font-semibold text-ink-primary">Span Attributes</h3>
              <pre className="overflow-x-auto rounded-lg border border-border-subtle bg-canvas p-3 font-mono text-[11px] text-ink-primary">
                {JSON.stringify(selectedSpan.attributes, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
