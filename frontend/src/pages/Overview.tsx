import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, FlaskConical, Play, Plug } from "lucide-react";
import {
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
import { integrationsApi } from "../api/integrations";
import { Button } from "../components/ui/Button";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import type { NavKey } from "../layouts/nav";
import { formatBstShort, formatHumanLabel, formatPct, formatRelativeAge } from "../lib/format";

export function Overview({
  onNavigate,
  onOpenRun,
  onOpenIncident,
}: {
  onNavigate: (nav: NavKey) => void;
  onOpenRun: (runId: string) => void;
  onOpenIncident: (incidentId: string) => void;
}) {
  const health = useQuery({
    queryKey: ["platform-health"],
    queryFn: api.platformHealth,
    refetchInterval: 10000,
  });
  const readiness = useQuery({
    queryKey: ["scenario-lab-readiness"],
    queryFn: api.scenarioLabReadiness,
    refetchInterval: 10000,
  });
  const services = useQuery({ queryKey: ["services"], queryFn: api.services });
  const incidents = useQuery({
    queryKey: ["incidents"],
    queryFn: api.incidents,
    refetchInterval: 8000,
  });
  const evaluations = useQuery({
    queryKey: ["slo-evaluations-recent"],
    queryFn: () => api.sloEvaluations(24),
    refetchInterval: 15000,
  });
  const runs = useQuery({
    queryKey: ["scenario-lab-runs"],
    queryFn: api.scenarioLabRuns,
    refetchInterval: 8000,
  });
  const audit = useQuery({
    queryKey: ["audit-events-recent"],
    queryFn: () => api.auditEvents({ limit: 8 }),
    refetchInterval: 12000,
  });
  const safetyList = useQuery({
    queryKey: ["safety-evaluations"],
    queryFn: api.safetyEvaluations,
    refetchInterval: 12000,
  });
  const agentSessions = useQuery({
    queryKey: ["agent-sessions"],
    queryFn: api.agentSessions,
    refetchInterval: 12000,
  });
  const sagas = useQuery({
    queryKey: ["remediation-sagas"],
    queryFn: api.remediationSagas,
    refetchInterval: 12000,
  });
  const learning = useQuery({
    queryKey: ["learning-summary"],
    queryFn: api.learningSummary,
    refetchInterval: 15000,
  });
  const integrations = useQuery({
    queryKey: ["integrations"],
    queryFn: ({ signal }) => integrationsApi.list(signal),
    refetchInterval: 12000,
  });

  const activeIncidents = useMemo(
    () =>
      (incidents.data ?? []).filter(
        (i) => !["RESOLVED", "ESCALATED", "CLOSED"].includes(i.status ?? ""),
      ),
    [incidents.data],
  );
  const sev1Count = useMemo(
    () => activeIncidents.filter((i) => i.severity === "SEV-1").length,
    [activeIncidents],
  );
  const pendingApprovals = useMemo(() => {
    const s = (safetyList.data ?? []).filter((e) => e.approval?.status === "pending").length;
    const c = (agentSessions.data ?? []).filter((x) => x.checkpoint?.status === "pending").length;
    const g = (sagas.data ?? []).filter(
      (x) => x.status === "waiting_for_review" || x.status === "verified",
    ).length;
    return s + c + g;
  }, [safetyList.data, agentSessions.data, sagas.data]);

  const latestValidEval = useMemo(
    () => (evaluations.data ?? []).find((e) => e.window?.sli !== null),
    [evaluations.data],
  );

  const chartData = useMemo(() => {
    return [...(evaluations.data ?? [])]
      .reverse()
      .map((ev) => ({
        time: formatBstShort(ev.evaluated_at),
        service: ev.service,
        sliPct: ev.window?.sli !== null ? Number(ev.window.sli) * 100 : null,
        burn: ev.window?.burn !== null ? Number(ev.window.burn) : null,
        incidentId: ev.incident_id,
      }));
  }, [evaluations.data]);

  const rd = readiness.data;
  const ph = health.data;
  const prov = rd?.groq;

  const pipelineStages = useMemo(() => {
    const hasTelemetry = Boolean(ph?.telemetry && Object.values(ph.telemetry).some((t) => t.status === "ready"));
    const hasEvals = (evaluations.data ?? []).length > 0;
    const hasInv = (learning.data?.total_investigations ?? 0) > 0;
    const hasAgent = (agentSessions.data ?? []).length > 0;
    const hasSafety = (safetyList.data ?? []).length > 0;
    const hasSaga = (sagas.data ?? []).length > 0;
    const hasVerify = (sagas.data ?? []).some((s) => Boolean(s.verification));
    const hasLearn =
      (learning.data?.reviewed_count ?? 0) > 0 || (learning.data?.correction_records_count ?? 0) > 0;

    return [
      { stage: "Collect", state: hasTelemetry ? "ready" : "unknown" },
      { stage: "Observe", state: hasEvals ? "ready" : "pending" },
      { stage: "Correlate", state: hasInv ? "ready" : "pending" },
      { stage: "Attribute", state: hasAgent || hasInv ? "ready" : "pending" },
      { stage: "Decide", state: hasSafety ? "ready" : "pending" },
      { stage: "Remediate", state: hasSaga ? "ready" : ph?.simulator === "enabled" ? "ready" : "disabled" },
      { stage: "Verify", state: hasVerify ? "verified" : "pending" },
      { stage: "Learn", state: hasLearn ? "partial" : "pending" },
    ];
  }, [ph, evaluations.data, learning.data, agentSessions.data, safetyList.data, sagas.data]);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Operational Command Center"
        subtitle="Real-time reliability, evidence correlation, safety governance, and automated recovery verification across the Kolapata Pay service mesh."
        actions={
          <>
            <Button
              variant="secondary"
              size="sm"
              icon={<Plug className="size-3.5" />}
              onClick={() => onNavigate("integrations")}
            >
              Connect Application
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => onNavigate("topology")}
            >
              View Service Topology
            </Button>
            <Button
              variant="primary"
              size="md"
              icon={<FlaskConical className="size-4" />}
              onClick={() => onNavigate("scenario-lab")}
            >
              Launch Scenario Lab
            </Button>
          </>
        }
      />

      {health.isError && (
        <ErrorState error={health.error} onRetry={() => void health.refetch()} title="Platform health unavailable" />
      )}

      {/* Top Real-Data KPI Strip */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        <MetricCard
          label="Latest Valid SLI"
          value={latestValidEval?.window?.sli ? formatPct(latestValidEval.window.sli, 3) : "Unavailable"}
          hint={latestValidEval ? `${latestValidEval.service} · obj 99.90%` : "No complete window"}
          tone={
            latestValidEval?.window?.sli
              ? Number(latestValidEval.window.sli) >= 0.999
                ? "success"
                : "danger"
              : "neutral"
          }
          onClick={() => onNavigate("reliability")}
        />
        <MetricCard
          label="Active Incidents"
          value={incidents.isPending ? "…" : activeIncidents.length}
          hint={`${incidents.data?.length ?? 0} total recorded`}
          tone={activeIncidents.length > 0 ? "warning" : "success"}
          onClick={() => onNavigate("incidents")}
        />
        <MetricCard
          label="Critical (SEV-1)"
          value={incidents.isPending ? "…" : sev1Count}
          hint={sev1Count > 0 ? "Immediate attention" : "None active"}
          tone={sev1Count > 0 ? "danger" : "success"}
          onClick={() => onNavigate("incidents")}
        />
        <MetricCard
          label="Pending Approvals"
          value={pendingApprovals}
          hint={pendingApprovals > 0 ? "Operator decision waiting" : "Inbox clear"}
          tone={pendingApprovals > 0 ? "warning" : "neutral"}
          onClick={() => onNavigate("approvals")}
        />
        <MetricCard
          label="Platform Error Budget"
          value={ph?.slo ? formatPct(ph.slo.error_budget_remaining, 1) : "Unavailable"}
          hint={ph?.slo?.history ? `1h coverage ${formatPct(ph.slo.coverage, 1)}` : "Unknown coverage"}
          tone={ph?.slo?.error_budget_remaining === null ? "neutral" : (ph?.slo?.error_budget_remaining ?? 0) > 0.25 ? "success" : "danger"}
          onClick={() => onNavigate("platform")}
        />
        <MetricCard
          label="Agent Readiness"
          value={prov?.status ?? "unknown"}
          hint={`${prov?.provider ?? "rules"}${prov?.model ? ` · ${prov.model}` : ""}`}
          tone={prov?.status === "operational" ? "success" : prov?.status === "unavailable" ? "danger" : "info"}
          onClick={() => onNavigate("agent")}
        />
        <MetricCard
          label="HA Replicas & Worker"
          value={
            ph
              ? `${Object.values(ph.replicas).filter((s) => s === "healthy").length}/${Object.keys(ph.replicas).length} · ${ph.worker.status}`
              : "Checking"
          }
          hint={ph?.worker.heartbeat_age_seconds != null ? `Worker ${formatRelativeAge(ph.worker.heartbeat_age_seconds)}` : "Heartbeat unknown"}
          tone={ph?.worker.status === "healthy" && ph?.database === "ready" ? "success" : "warning"}
          onClick={() => onNavigate("platform")}
        />
      </div>

      {/* Eight-Stage Pipeline Rail */}
      <Panel
        dense
        title="Eight-Stage Operational Pipeline"
        subtitle="Reflects actual persisted stage capabilities and recent runtime activity (Learn represents advisory correction reuse; no automated retraining)."
        aside={
          <Button size="sm" variant="ghost" onClick={() => onNavigate("scenario-lab")} icon={<Play className="size-3.5" />}>
            Run Scenario A–R ({rd ? `${rd.fixtures_valid}/${rd.fixtures_total} ready` : "checking"})
          </Button>
        }
      >
        <div className="grid gap-2 sm:grid-cols-4 lg:grid-cols-8">
          {pipelineStages.map((s, idx) => (
            <div
              key={s.stage}
              className="flex items-center justify-between gap-2 rounded-md border border-border-subtle bg-surface-elevated px-3 py-2 lg:flex-col lg:items-start"
            >
              <span className="font-mono text-[11px] font-medium text-ink-secondary">
                {idx + 1}. {s.stage}
              </span>
              <StatusPill status={s.state} />
            </div>
          ))}
        </div>
      </Panel>

      {/* Main Split: Reliability Chart + Active Incidents */}
      <div className="grid gap-5 xl:grid-cols-12">
        <Panel
          className="xl:col-span-7"
          title="Observed Availability Trend"
          subtitle="Persisted SLO evaluations (Bangladesh Standard Time). Gaps in lines indicate missing or incomplete windows—never interpolated."
          aside={
            <Button size="sm" variant="ghost" onClick={() => onNavigate("reliability")} icon={<ArrowRight className="size-3.5" />}>
              Full Reliability
            </Button>
          }
        >
          {evaluations.isPending ? (
            <SkeletonBlock rows={4} />
          ) : chartData.length === 0 ? (
            <EmptyState
              title="No SLO evaluations recorded yet"
              description="Run a scenario from Scenario Lab or evaluate stored requests in Reliability."
              action={
                <Button size="sm" variant="primary" onClick={() => onNavigate("scenario-lab")}>
                  Open Scenario Lab
                </Button>
              }
            />
          ) : (
            <div className="space-y-2">
              <div className="h-60 w-full" aria-label="Availability trend chart">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 16, right: 16, left: 0, bottom: 4 }}>
                    <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
                    <XAxis
                      dataKey="time"
                      tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                      stroke="var(--border-subtle)"
                    />
                    <YAxis
                      domain={[80, 102]}
                      tickFormatter={(v) => (v <= 100 ? `${v}%` : "")}
                      tick={{ fontSize: 10, fill: "var(--text-muted)" }}
                      stroke="var(--border-subtle)"
                      width={44}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--bg-surface)",
                        borderColor: "var(--border-subtle)",
                        borderRadius: "6px",
                        fontSize: "12px",
                        color: "var(--text-primary)",
                      }}
                      formatter={(val: unknown) =>
                        typeof val === "number" ? [`${val.toFixed(3)}%`, "Eligible SLI"] : ["Unavailable", "Window"]
                      }
                    />
                    <ReferenceLine
                      y={99.9}
                      stroke="var(--warning)"
                      strokeDasharray="4 4"
                      label={{ value: "Objective 99.9%", position: "top", fontSize: 10, fill: "var(--warning)" }}
                    />
                    <Line
                      type="monotone"
                      dataKey="sliPct"
                      stroke="var(--brand)"
                      strokeWidth={2}
                      dot={{ r: 3, fill: "var(--brand)" }}
                      connectNulls={false}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <p className="text-[11px] text-ink-muted">
                Text summary: {chartData.length} recent evaluations shown across persisted services;{" "}
                {chartData.filter((d) => d.sliPct === null).length} window(s) had missing coverage.
              </p>
            </div>
          )}
        </Panel>

        <Panel
          className="xl:col-span-5"
          title="Active & Recent Incidents"
          subtitle="Click an incident row to open its unified operational workspace."
          aside={
            <Button size="sm" variant="ghost" onClick={() => onNavigate("incidents")}>
              All ({incidents.data?.length ?? 0})
            </Button>
          }
        >
          {incidents.isPending ? (
            <SkeletonBlock rows={4} />
          ) : (incidents.data ?? []).length === 0 ? (
            <EmptyState
              title="No active incidents"
              description="Kolapata Pay mesh is quiet. Launch Scenario A in Scenario Lab to observe a complete incident lifecycle."
            />
          ) : (
            <div className="divide-y divide-border-subtle">
              {(incidents.data ?? []).slice(0, 6).map((inc) => (
                <div
                  key={inc.id}
                  className="flex items-start justify-between gap-3 py-2.5 first:pt-0 last:pb-0"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <StatusPill status={inc.severity} />
                      <StatusPill status={inc.status ?? "DETECTED"} />
                      <button
                        type="button"
                        onClick={() => onOpenIncident(inc.id)}
                        className="truncate text-xs font-semibold text-ink-primary hover:text-brand hover:underline"
                      >
                        {inc.service} · {formatHumanLabel(inc.condition)}
                      </button>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-ink-secondary">
                      <IdBadge id={inc.id} keep={10} onClick={() => onOpenIncident(inc.id)} />
                      <span>{formatBstShort(inc.detected_at)}</span>
                      <span>· attr: {inc.attribution}</span>
                    </div>
                  </div>
                  <Button size="sm" variant="secondary" onClick={() => onOpenIncident(inc.id)}>
                    Workspace
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>

      {(integrations.data?.items.length ?? 0) > 0 && (
        <Panel
          dense
          title={`Connected External Applications (${integrations.data!.items.length})`}
          subtitle="Live OpenTelemetry services ingested through /v1/{metrics,logs,traces} (isolated from Scenario Lab)."
          aside={
            <Button size="sm" variant="ghost" onClick={() => onNavigate("integrations")}>
              Manage Integrations
            </Button>
          }
        >
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {integrations.data!.items.map((app) => (
              <button
                key={app.id}
                type="button"
                onClick={() => onNavigate("integrations")}
                className="flex items-center justify-between gap-3 rounded-md border border-border-subtle bg-surface-elevated p-2.5 text-left hover:border-border-strong"
              >
                <div className="min-w-0">
                  <div className="truncate text-xs font-semibold text-ink-primary">
                    {app.name} ({app.service_name})
                  </div>
                  <div className="truncate font-mono text-[10px] text-ink-muted">
                    {app.canonical_service_id ?? "Waiting for telemetry"} · {app.environment}
                  </div>
                </div>
                <StatusPill
                  status={app.status.replaceAll("_", " ")}
                  tone={
                    app.status === "connected"
                      ? "success"
                      : app.status === "disabled"
                        ? "danger"
                        : app.status === "waiting_for_telemetry"
                          ? "neutral"
                          : "warning"
                  }
                />
              </button>
            ))}
          </div>
        </Panel>
      )}

      {/* Bottom: Service Health Grid + Recent Scenario Runs + Audit Activity */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Panel
          className="lg:col-span-4"
          title="Kolapata Pay Service Health"
          subtitle="Derived from persisted catalog & active incident state."
          aside={
            <Button size="sm" variant="ghost" onClick={() => onNavigate("topology")}>
              Graph
            </Button>
          }
        >
          {services.isPending ? (
            <SkeletonBlock rows={4} />
          ) : (
            <div className="grid gap-2 sm:grid-cols-2">
              {(services.data ?? []).map((svc) => {
                const openInc = activeIncidents.find((i) => i.service === svc.id);
                const status = openInc ? "degraded" : "healthy";
                return (
                  <button
                    key={svc.id}
                    type="button"
                    onClick={() => (openInc ? onOpenIncident(openInc.id) : onNavigate("topology"))}
                    className="flex flex-col justify-between rounded-md border border-border-subtle bg-surface-elevated p-2.5 text-left hover:border-border-strong"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate font-mono text-xs font-semibold text-ink-primary">
                        {svc.id}
                      </span>
                      <StatusPill status={status} />
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[11px] text-ink-muted">
                      <span>{svc.owning_team}</span>
                      <span>{svc.critical_path ? "Critical" : svc.edge_path ? "Edge" : "Internal"}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </Panel>

        <Panel
          className="lg:col-span-4"
          title="Recent Scenario Runs"
          subtitle="Latest replays executed through Scenario Lab."
          aside={
            <Button size="sm" variant="ghost" onClick={() => onNavigate("scenario-lab")}>
              Lab
            </Button>
          }
        >
          {runs.isPending ? (
            <SkeletonBlock rows={4} />
          ) : (runs.data ?? []).length === 0 ? (
            <EmptyState
              title="No scenario runs yet"
              description="Launch any official scenario A–R from Scenario Lab."
            />
          ) : (
            <div className="divide-y divide-border-subtle">
              {(runs.data ?? []).slice(0, 6).map((r) => (
                <div key={r.id} className="flex items-center justify-between gap-2 py-2 text-xs first:pt-0 last:pb-0">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-surface-secondary px-1.5 py-0.5 font-mono text-[11px] font-bold text-ink-primary">
                        {r.scenario_id}
                      </span>
                      <IdBadge id={r.id} keep={8} onClick={() => onOpenRun(r.id)} />
                    </div>
                    <div className="mt-0.5 text-[11px] text-ink-muted">
                      {r.reasoning_mode} · {formatBstShort(r.created_at)}
                    </div>
                  </div>
                  <StatusPill status={r.status} />
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel
          className="lg:col-span-4"
          title="Recent Audit Events"
          subtitle="Latest entries from append-only PostgreSQL event store."
          aside={
            <Button size="sm" variant="ghost" onClick={() => onNavigate("audit")}>
              Audit Log
            </Button>
          }
        >
          {audit.isPending ? (
            <SkeletonBlock rows={4} />
          ) : (audit.data?.items ?? []).length === 0 ? (
            <EmptyState title="No audit events" description="Run a scenario or operator action to populate events." />
          ) : (
            <div className="divide-y divide-border-subtle">
              {(audit.data?.items ?? []).slice(0, 6).map((evt) => (
                <div key={evt.event_id} className="py-2 text-xs first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-mono font-medium text-ink-primary">
                      {evt.event_type}
                    </span>
                    <span className="shrink-0 font-mono text-[10px] text-ink-muted">
                      #{evt.sequence}
                    </span>
                  </div>
                  <div className="mt-0.5 flex items-center justify-between gap-2 text-[11px] text-ink-muted">
                    <span className="truncate font-mono">{evt.aggregate_id}</span>
                    <span className="shrink-0">{formatBstShort(evt.occurred_at)}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
