import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { formatBst, formatPct, formatRelativeAge } from "../lib/format";

export function Platform({ onOpenIncident }: { onOpenIncident?: (incidentId: string) => void }) {
  const health = useQuery({
    queryKey: ["platform-health"],
    queryFn: api.platformHealth,
    refetchInterval: 10000,
  });
  const groups = useQuery({
    queryKey: ["platform-alert-groups"],
    queryFn: api.platformAlertGroups,
    refetchInterval: 15000,
  });

  const data = health.data;
  const sloPct = data?.slo.measured != null ? Math.round(data.slo.measured * 10000) / 100 : null;
  const covPct = data?.slo.coverage != null ? Math.round(data.slo.coverage * 100) : null;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Platform Health & HA Observability"
        subtitle="Monitors PROHORI.AI API replicas behind HAProxy, durable PostgreSQL worker heartbeat, outbox delivery, platform SLO, and mandatory alert rules."
      />

      {health.isError && (
        <ErrorState error={health.error} onRetry={() => void health.refetch()} title="Platform health unavailable" />
      )}

      {health.isPending ? (
        <SkeletonBlock rows={6} />
      ) : data ? (
        <>
          {/* Summary KPI Strip */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              label="Platform Availability SLO"
              value={formatPct(data.slo.measured, 2)}
              hint={`Target ${formatPct(data.slo.target, 2)} · ${data.slo.eligible ?? 0} readiness probes`}
              tone={
                data.slo.measured == null
                  ? "neutral"
                  : data.slo.measured >= data.slo.target
                    ? "success"
                    : "danger"
              }
            />
            <MetricCard
              label="1h Coverage & Budget"
              value={formatPct(data.slo.coverage, 1)}
              hint={`History: ${data.slo.history} · Budget left: ${formatPct(data.slo.error_budget_remaining, 1)}`}
              tone={data.slo.history === "complete" ? "success" : "warning"}
            />
            <MetricCard
              label="Worker Heartbeat"
              value={data.worker.status}
              hint={
                data.worker.heartbeat_age_seconds != null
                  ? `Last beat ${formatRelativeAge(data.worker.heartbeat_age_seconds)}`
                  : "Heartbeat unavailable"
              }
              tone={data.worker.status === "healthy" ? "success" : "danger"}
            />
            <MetricCard
              label="Transactional Outbox"
              value={`${data.queue?.outbox_delivered ?? 0} delivered`}
              hint={`${data.queue?.outbox_pending ?? 0} pending · ${data.queue?.outbox_failed ?? 0} failed`}
              tone={(data.queue?.outbox_failed ?? 0) === 0 ? "success" : "danger"}
            />
          </div>

          {/* Component Inventory */}
          <Panel
            dense
            title="Infrastructure Component Inventory"
            subtitle={data.observed_at ? `Observed ${formatBst(data.observed_at)}` : undefined}
          >
            <div className="grid gap-2.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 text-xs">
              {Object.entries({
                HAProxy: data.load_balancer,
                ...data.replicas,
                PostgreSQL: data.database,
                Worker: data.worker.status,
                ...Object.fromEntries(
                  Object.entries(data.telemetry).map(([name, val]) => [name.toUpperCase(), val.status]),
                ),
                [`AI (${data.reasoning.provider})`]: data.reasoning.status,
                Simulator: data.simulator,
              }).map(([name, status]) => (
                <div
                  key={name}
                  className="flex items-center justify-between gap-2 rounded-md border border-border-subtle bg-surface-elevated px-3 py-2.5"
                >
                  <span className="font-mono font-medium text-ink-primary">{name}</span>
                  <StatusPill status={status} />
                </div>
              ))}
            </div>
          </Panel>

          {/* Platform SLO Progress + Queue & Worker Metrics */}
          <div className="grid gap-5 lg:grid-cols-2">
            <Panel dense title="Platform SLO & Acquisition Freshness">
              <div className="space-y-4 text-xs">
                <div>
                  <div className="mb-1 flex justify-between font-mono text-[11px] text-ink-secondary">
                    <span>API Availability (Objective {formatPct(data.slo.target, 2)})</span>
                    <span>{sloPct !== null ? `${sloPct.toFixed(2)}%` : "Unavailable"}</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-surface-secondary">
                    <div
                      className="h-full bg-tone-success"
                      style={{ width: `${Math.min(100, Math.max(0, sloPct ?? 0))}%` }}
                    />
                  </div>
                </div>

                <div>
                  <div className="mb-1 flex justify-between font-mono text-[11px] text-ink-secondary">
                    <span>1-Hour Probe Coverage ({data.slo.history})</span>
                    <span>{covPct !== null ? `${covPct}%` : "Unavailable"}</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-surface-secondary">
                    <div
                      className="h-full bg-brand"
                      style={{ width: `${Math.min(100, Math.max(0, covPct ?? 0))}%` }}
                    />
                  </div>
                </div>

                {data.queue ? (
                  <div className="grid grid-cols-2 gap-2 pt-1 font-mono text-[11px]">
                    <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                      <div className="text-ink-muted">Eval Jobs Queue</div>
                      <div className="mt-0.5 text-ink-primary">
                        {data.queue.jobs_pending} pend · {data.queue.jobs_running} run · {data.queue.jobs_failed} fail
                      </div>
                    </div>
                    <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                      <div className="text-ink-muted">Last Ingest / Eval</div>
                      <div className="mt-0.5 text-ink-primary">
                        {typeof data.queue.ingested === "number"
                          ? formatRelativeAge(Date.now() / 1000 - data.queue.ingested)
                          : "—"}
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-ink-muted">Shared queue metrics unavailable.</p>
                )}
              </div>
            </Panel>

            <Panel dense title="Mandatory Platform Alert Rules (Prometheus)">
              {!data.alerts ? (
                <EmptyState
                  title="Alert state unavailable"
                  description="Enable HA Prometheus alerting overlay to query rule evaluations."
                />
              ) : (
                <div className="space-y-2.5 text-xs">
                  {data.alerts.map((alert) => (
                    <div
                      key={alert.name}
                      className="rounded-md border border-border-subtle bg-surface-elevated p-3 space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono font-semibold text-ink-primary">{alert.name}</span>
                        <StatusPill status={alert.state} />
                      </div>
                      {alert.active_since && (
                        <div className="text-[11px] text-tone-danger">
                          Active since {formatBst(alert.active_since)}
                        </div>
                      )}
                      {alert.runbook && (
                        <div className="font-mono text-[11px] text-ink-muted">Runbook: {alert.runbook}</div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Panel>
          </div>
        </>
      ) : null}

      {/* Shared Confirmed Causes */}
      <Panel dense title="Confirmed Shared-Cause Incident Clusters">
        {groups.isError ? (
          <ErrorState error={groups.error} onRetry={() => void groups.refetch()} />
        ) : !groups.data?.groups.length ? (
          <p className="text-xs text-ink-secondary">
            No linked incidents share a confirmed common cause in the recent window.{" "}
            {(groups.data?.ungrouped.length ?? 0) > 0 &&
              `${groups.data!.ungrouped.length} incident(s) remain separated in the inbox.`}
          </p>
        ) : (
          <div className="space-y-2 text-xs">
            {groups.data.groups.map((group) => (
              <div
                key={group.primary}
                className="rounded-md border border-border-subtle bg-surface-elevated p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-ink-primary">{group.dependency}</span>
                  <StatusPill status={group.status} />
                </div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {group.members.map((m) => (
                    <IdBadge
                      key={m.incident}
                      id={m.incident}
                      keep={8}
                      prefix={`${m.service}${m.incident === group.primary ? " ★" : ""}`}
                      onClick={onOpenIncident ? () => onOpenIncident(m.incident) : undefined}
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
