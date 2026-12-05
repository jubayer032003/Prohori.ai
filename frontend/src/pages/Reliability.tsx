import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { formatBst, formatBstShort, formatHumanLabel } from "../lib/format";
import type { Evaluation } from "../types/models";

const fieldCls =
  "rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary";

const scenarioDataFields = [
  "scenario",
  "request_observations",
  "observations",
  "metric_series",
  "log_lines",
  "trace_spans",
  "config_revisions",
];

const pct = (value: string | null) =>
  value === null ? "Unavailable" : `${(Number(value) * 100).toFixed(4)}%`;
const burn = (value: string | null) =>
  value === null ? "Unavailable" : `${Number(value).toFixed(3)}x`;

export function Reliability({
  initialServiceId,
  onOpenIncident,
  onOpenEvidence,
}: {
  initialServiceId?: string;
  onOpenIncident?: (incidentId: string) => void;
  onOpenEvidence?: () => void;
}) {
  const toast = useToast();
  const services = useQuery({ queryKey: ["services"], queryFn: api.services });
  const replays = useQuery({ queryKey: ["replays"], queryFn: api.replays, refetchInterval: 8000 });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents, refetchInterval: 8000 });
  const monitoring = useQuery({ queryKey: ["monitoring"], queryFn: api.monitoring, refetchInterval: 8000 });
  const recentEvals = useQuery({
    queryKey: ["slo-evaluations-history"],
    queryFn: () => api.sloEvaluations(30),
    refetchInterval: 15000,
  });

  const [service, setService] = useState(initialServiceId || "gateway-edge");
  useEffect(() => {
    if (initialServiceId) setService(initialServiceId);
  }, [initialServiceId]);
  const [replay, setReplay] = useState("");
  const [replayFilter, setReplayFilter] = useState("");
  const [route, setRoute] = useState("");
  const [minutes, setMinutes] = useState(5);
  const [objective, setObjective] = useState(99.9);
  const [latency, setLatency] = useState(250);
  const [minimum, setMinimum] = useState(100);
  const [method, setMethod] = useState("occurrences");
  const [savedDefaults, setSavedDefaults] = useState(false);
  const [merchantFilter, setMerchantFilter] = useState("");
  const [previous, setPrevious] = useState<Evaluation>();
  const [policyDraft, setPolicyDraft] = useState<string>();

  const policy = useQuery({
    queryKey: ["reliability-policy", service],
    queryFn: () => api.reliabilityPolicy(service),
  });
  const policySave = useMutation({
    mutationFn: ({ text, dryRun }: { text: string; dryRun: boolean }) => {
      const options: unknown = JSON.parse(text);
      if (!options || typeof options !== "object" || Array.isArray(options)) {
        throw new Error("Policy overrides must be a JSON object");
      }
      if (scenarioDataFields.some((f) => Object.hasOwn(options, f))) {
        throw new Error("This JSON contains scenario data. Open Scenario Lab to run a bundled replay.");
      }
      return api.saveReliabilityPolicy(service, { ...options, dry_run: dryRun });
    },
    onSuccess: (res, vars) => {
      void policy.refetch();
      toast.push({
        title: vars.dryRun ? "Policy overrides validated" : "Service SLO defaults saved",
        detail: `Revision ${res.revision.slice(0, 12)}`,
        tone: "success",
      });
    },
  });

  const evaluation = useMutation({
    mutationFn: api.evaluate,
    onSuccess: () => {
      void incidents.refetch();
      void recentEvals.refetch();
    },
  });
  const counters = useMutation({ mutationFn: api.counterEvaluation });

  const result = evaluation.data;

  function run(dryRun: boolean, reuseWindow = false) {
    setPrevious(result);
    evaluation.mutate({
      service,
      replay: replay || null,
      route: route || null,
      dry_run: dryRun,
      ...(savedDefaults
        ? {}
        : { minutes, target: objective / 100, method, minimum, latency_ms: latency }),
      end: reuseWindow ? result?.evaluated_at : undefined,
    });
  }

  const trendData = useMemo(() => {
    return [...(recentEvals.data ?? [])]
      .filter((e) => !service || e.service === service)
      .reverse()
      .map((e) => ({
        time: formatBstShort(e.evaluated_at),
        sliPct: e.window?.sli !== null ? Number(e.window.sli) * 100 : null,
        burn: e.window?.burn !== null ? Number(e.window.burn) : null,
      }));
  }, [recentEvals.data, service]);

  const completedReplays = useMemo(() => {
    const q = replayFilter.trim().toLowerCase();
    return (replays.data ?? [])
      .filter((r) => r.status === "completed")
      .filter((r) => !q || r.scenario_id.toLowerCase().includes(q) || r.id.toLowerCase().includes(q))
      .slice(0, 25);
  }, [replays.data, replayFilter]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Reliability Intelligence & SLO Engine"
        subtitle="Exact multi-window availability, four-tier burn evaluation, exclusion counterfactuals, and merchant/route/replica impact attribution."
      />

      {/* Evaluation Trend Chart */}
      <Panel
        dense
        title={`Availability History — ${service}`}
        subtitle="Connects only valid observed windows (`connectNulls={false}`). Missing coverage stays visibly gapped."
      >
        {recentEvals.isPending ? (
          <SkeletonBlock rows={3} />
        ) : trendData.length === 0 ? (
          <EmptyState
            title={`No persisted evaluations for ${service}`}
            description="Run an evaluation below or trigger a scenario in Scenario Lab."
          />
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="h-52 w-full" aria-label="Service SLI trend">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData}>
                  <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
                  <XAxis dataKey="time" tick={{ fontSize: 10, fill: "var(--text-muted)" }} />
                  <YAxis domain={[75, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10, fill: "var(--text-muted)" }} width={42} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--bg-surface)",
                      borderColor: "var(--border-subtle)",
                      fontSize: "11px",
                    }}
                  />
                  <ReferenceLine y={objective} stroke="var(--warning)" strokeDasharray="4 4" />
                  <Line type="monotone" dataKey="sliPct" stroke="var(--brand)" strokeWidth={2} dot={{ r: 3 }} connectNulls={false} isAnimationActive={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <div className="h-52 w-full" aria-label="Burn rate history">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trendData}>
                  <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
                  <XAxis dataKey="time" tick={{ fontSize: 10, fill: "var(--text-muted)" }} />
                  <YAxis tick={{ fontSize: 10, fill: "var(--text-muted)" }} width={42} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--bg-surface)",
                      borderColor: "var(--border-subtle)",
                      fontSize: "11px",
                    }}
                  />
                  <ReferenceLine y={14.4} stroke="var(--danger)" strokeDasharray="3 3" />
                  <Bar dataKey="burn" fill="var(--info)" radius={[3, 3, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </Panel>

      {/* Evaluation Workbench */}
      <Panel dense title="Evaluate Stored Scope & Policy">
        <form
          className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
          onSubmit={(e) => {
            e.preventDefault();
            run(true);
          }}
        >
          <label className="grid gap-1 text-xs text-ink-secondary">
            Service
            <select
              className={fieldCls}
              value={service}
              onChange={(e) => {
                setService(e.target.value);
                setPolicyDraft(undefined);
                policySave.reset();
              }}
            >
              {(services.data ?? []).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.application_id ? `[App] ${item.name} — ${item.id}` : item.id}
                </option>
              ))}
            </select>
          </label>

          <label className="grid gap-1 text-xs text-ink-secondary">
            Filter Replays
            <input
              className={fieldCls}
              value={replayFilter}
              onChange={(e) => setReplayFilter(e.target.value)}
              placeholder="Filter scenario ID…"
            />
          </label>

          <label className="grid gap-1 text-xs text-ink-secondary">
            Data Source (Replay Session)
            <select className={fieldCls} value={replay} onChange={(e) => setReplay(e.target.value)}>
              <option value="">Stored live requests</option>
              {completedReplays.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.scenario_id} · {item.id.slice(-8)} ({formatBstShort(item.created_at)})
                </option>
              ))}
            </select>
          </label>

          <label className="grid gap-1 text-xs text-ink-secondary">
            Route
            <input
              className={fieldCls}
              value={route}
              placeholder="All routes"
              maxLength={200}
              onChange={(e) => setRoute(e.target.value)}
            />
          </label>

          <label className="grid gap-1 text-xs text-ink-secondary">
            Window (minutes)
            <input
              className={fieldCls}
              type="number"
              required
              min="1"
              max="43200"
              value={minutes}
              onChange={(e) => setMinutes(e.target.valueAsNumber)}
            />
          </label>

          <label className="grid gap-1 text-xs text-ink-secondary">
            Objective (%)
            <input
              className={fieldCls}
              type="number"
              required
              min="0.001"
              max="99.999"
              step="0.001"
              value={objective}
              onChange={(e) => setObjective(e.target.valueAsNumber)}
            />
          </label>

          <label className="grid gap-1 text-xs text-ink-secondary">
            Latency (ms)
            <input
              className={fieldCls}
              type="number"
              required
              min="1"
              value={latency}
              onChange={(e) => setLatency(e.target.valueAsNumber)}
            />
          </label>

          <label className="grid gap-1 text-xs text-ink-secondary">
            Minimum requests
            <input
              className={fieldCls}
              type="number"
              required
              min="1"
              value={minimum}
              onChange={(e) => setMinimum(e.target.valueAsNumber)}
            />
          </label>

          <div className="flex flex-wrap items-center gap-2 sm:col-span-2 lg:col-span-4">
            <select
              aria-label="Budget method"
              className={fieldCls}
              value={method}
              onChange={(e) => setMethod(e.target.value)}
            >
              <option value="occurrences">Budget: Occurrences</option>
              <option value="timeslices">Budget: Timeslices</option>
            </select>
            <label className="flex items-center gap-1.5 text-xs text-ink-secondary">
              <input
                type="checkbox"
                checked={savedDefaults}
                onChange={(e) => setSavedDefaults(e.target.checked)}
              />
              Use saved policy defaults
            </label>
            <Button type="submit" variant="primary" size="sm" loading={evaluation.isPending}>
              Evaluate (Dry Run)
            </Button>
            {result && result.service === service && (
              <Button
                variant="secondary"
                size="sm"
                disabled={evaluation.isPending}
                onClick={() => run(true, true)}
              >
                Recompute Prior Time
              </Button>
            )}
            <Button
              variant="secondary"
              size="sm"
              disabled={evaluation.isPending}
              onClick={() => run(false)}
            >
              Evaluate &amp; Record
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={!route || counters.isPending}
              title={!route ? "Enter a route (e.g. edge-payment) to evaluate stored counters" : undefined}
              onClick={() => counters.mutate({ service, route, replay })}
            >
              Evaluate Route Counters
            </Button>
          </div>
        </form>
        {evaluation.isError && (
          <div className="mt-3">
            <ErrorState error={evaluation.error} title="Evaluation refused" />
          </div>
        )}
      </Panel>

      {/* Evaluation Output */}
      {result && (
        <div className="space-y-4">
          <div className="grid gap-3 md:grid-cols-3">
            <MetricCard
              label="Availability (Adjusted SLI)"
              value={pct(result.window.sli)}
              hint={`${result.window.failed} failed / ${result.window.eligible} eligible · ${formatHumanLabel(result.window.state)}${previous ? ` (prev ${pct(previous.window.sli)})` : ""}`}
              tone={result.window.sli && Number(result.window.sli) >= Number(result.objective) ? "success" : "danger"}
            />
            <MetricCard
              label="Latency Objective"
              value={pct(result.latency.sli)}
              hint={`p50/p95/p99: ${result.latency.p50 ?? "—"}/${result.latency.p95 ?? "—"}/${result.latency.p99 ?? "—"} ms (${result.latency.missing} missing)`}
              tone={result.latency.violated ? "warning" : "success"}
            />
            <MetricCard
              label="Error Budget Remaining"
              value={result.budget.remaining ?? "Unavailable"}
              hint={`${result.budget.method} · ${pct(result.budget.consumed)} consumed`}
            />
          </div>

          <Panel
            dense
            title="Four-Tier Burn Rate Decisions"
            subtitle={`Policy ${result.policy_version.slice(0, 12)} · ${
              result.detection ? `${result.detection.severity} ${formatHumanLabel(result.detection.condition)}` : "No incident condition established"
            }`}
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border-subtle text-[11px] uppercase text-ink-muted">
                    <th className="py-2 pr-3">Tier</th>
                    <th className="py-2 pr-3">Long Window</th>
                    <th className="py-2 pr-3">Short Window</th>
                    <th className="py-2 pr-3">Threshold</th>
                    <th className="py-2">Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-subtle">
                  {result.tiers.map((tier) => (
                    <tr key={tier.tier}>
                      <td className="py-2 pr-3 font-mono font-bold text-ink-primary">Tier {tier.tier}</td>
                      <td className="py-2 pr-3 font-mono">
                        {burn(tier.long.burn)} ({formatHumanLabel(tier.long.state)})
                      </td>
                      <td className="py-2 pr-3 font-mono">
                        {burn(tier.short.burn)} ({formatHumanLabel(tier.short.state)})
                      </td>
                      <td className="py-2 pr-3 font-mono">{tier.threshold}x</td>
                      <td className="py-2">
                        <StatusPill
                          status={tier.triggered === null ? "unknown" : tier.triggered ? "firing" : "inactive"}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <div className="grid gap-4 lg:grid-cols-2">
            <Panel dense title="Exclusion Counterfactuals & Internal Impact">
              <div className="space-y-3 text-xs">
                <div className="flex justify-between rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <span className="text-ink-secondary">Raw Attempt SLI</span>
                  <span className="font-mono font-semibold text-ink-primary">{pct(result.raw_sli)}</span>
                </div>
                {result.exclusions.map((ex) => (
                  <div key={ex.rule} className="rounded border border-border-subtle bg-surface-elevated p-2.5 space-y-1">
                    <div className="flex justify-between font-medium text-ink-primary">
                      <span>{formatHumanLabel(ex.rule)}</span>
                      <span className="font-mono">{ex.observations} obs · {ex.logical_requests} reqs</span>
                    </div>
                    <p className="text-ink-secondary">
                      {ex.explanation}. Counterfactual SLI without rule: <strong className="font-mono text-ink-primary">{pct(ex.counterfactual.sli)}</strong>
                    </p>
                  </div>
                ))}
                <div className="grid grid-cols-2 gap-2 pt-1 font-mono">
                  <div className="rounded border border-border-subtle p-2">Internal error: {pct(result.impact.internal_error_rate)}</div>
                  <div className="rounded border border-border-subtle p-2">User error: {pct(result.impact.user_error_rate)}</div>
                  <div className="rounded border border-border-subtle p-2">Load amp: {burn(result.impact.load_amplification)}</div>
                  <div className="rounded border border-border-subtle p-2">Canary / Shed: {pct(result.impact.canary_share)} / {pct(result.impact.shedding_rate)}</div>
                </div>
              </div>
            </Panel>

            <Panel
              dense
              title="Merchant, Route & Replica Impact"
              aside={
                <input
                  type="search"
                  value={merchantFilter}
                  onChange={(e) => setMerchantFilter(e.target.value)}
                  placeholder="Filter merchant…"
                  className={fieldCls}
                />
              }
            >
              <div className="space-y-3 text-xs">
                <div>
                  <div className="mb-1 font-medium text-ink-primary">Routes ({result.routes.length})</div>
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {result.routes.map((rt) => (
                      <div key={rt.id} className="flex justify-between rounded border border-border-subtle bg-surface-elevated px-2.5 py-1.5 font-mono">
                        <span>{rt.id}</span>
                        <span>{pct(rt.sli)} ({rt.failed}/{rt.eligible})</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="mb-1 font-medium text-ink-primary">Merchants ({result.merchants.length})</div>
                  <div className="max-h-36 space-y-1 overflow-y-auto">
                    {result.merchants
                      .filter((m) => m.id.toLowerCase().includes(merchantFilter.toLowerCase()))
                      .slice(0, 20)
                      .map((m) => (
                        <div key={m.id} className="flex justify-between rounded border border-border-subtle bg-surface-elevated px-2.5 py-1 font-mono">
                          <span>{m.id}</span>
                          <span>{pct(m.sli)} ({m.failed}/{m.eligible})</span>
                        </div>
                      ))}
                  </div>
                </div>
                {!!result.impact.replicas?.length && (
                  <div>
                    <div className="mb-1 font-medium text-ink-primary">Replicas ({result.impact.replicas.length})</div>
                    <div className="grid gap-1.5 sm:grid-cols-2">
                      {result.impact.replicas.map((rep) => (
                        <div key={rep.id} className="flex items-center justify-between rounded border border-border-subtle bg-surface-elevated px-2.5 py-1 font-mono">
                          <span className="truncate">{rep.id}</span>
                          <StatusPill status={rep.state} />
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                {onOpenEvidence && (
                  <Button size="sm" variant="ghost" onClick={onOpenEvidence}>
                    Inspect {result.evidence_ids.length} Evidence Records →
                  </Button>
                )}
              </div>
            </Panel>
          </div>
        </div>
      )}

      {/* Policy Editor + Live Monitoring Status */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel dense title={`Service Policy Overrides (${service})`}>
          {policy.isPending ? (
            <SkeletonBlock rows={3} />
          ) : policy.data ? (
            <div className="space-y-3 text-xs">
              <textarea
                rows={6}
                aria-label="Service SLO policy overrides JSON"
                className={`${fieldCls} w-full font-mono`}
                value={policyDraft ?? JSON.stringify(policy.data.overrides, null, 2)}
                onChange={(e) => setPolicyDraft(e.target.value)}
              />
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={policySave.isPending}
                  onClick={() =>
                    policySave.mutate({
                      text: policyDraft ?? JSON.stringify(policy.data!.overrides),
                      dryRun: true,
                    })
                  }
                >
                  Validate Overrides
                </Button>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={policySave.isPending}
                  onClick={() =>
                    policySave.mutate({
                      text: policyDraft ?? JSON.stringify(policy.data!.overrides),
                      dryRun: false,
                    })
                  }
                >
                  Save Defaults
                </Button>
              </div>
              {policySave.isError && <ErrorState error={policySave.error} title="Policy update rejected" />}
            </div>
          ) : null}
        </Panel>

        <Panel dense title="Scheduled Acquisition & Incident Links">
          {monitoring.isPending ? (
            <SkeletonBlock rows={3} />
          ) : monitoring.data ? (
            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-ink-secondary">Continuous Acquisition:</span>
                <StatusPill status={monitoring.data.ingestion_enabled ? "enabled" : "disabled"} />
              </div>
              {monitoring.data.ingestion && (
                <div className="font-mono text-[11px] text-ink-secondary">
                  Watermark: {formatBst(monitoring.data.ingestion.watermark)} · Rejected:{" "}
                  {monitoring.data.ingestion.rejected}
                </div>
              )}
              <div className="divide-y divide-border-subtle pt-1">
                {(incidents.data ?? []).slice(0, 5).map((inc) => (
                  <div key={inc.id} className="flex items-center justify-between py-1.5">
                    <div className="flex items-center gap-2">
                      <StatusPill status={inc.severity} />
                      <IdBadge
                        id={inc.id}
                        keep={8}
                        onClick={onOpenIncident ? () => onOpenIncident(inc.id) : undefined}
                      />
                    </div>
                    <span className="font-mono text-[11px] text-ink-muted">{formatBstShort(inc.detected_at)}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </Panel>
      </div>
    </div>
  );
}
