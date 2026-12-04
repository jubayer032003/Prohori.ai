import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBst, formatHumanLabel } from "../lib/format";
import type { AgentEvent, AgentSession } from "../types/agent";

export function Agent({ onOpenTrace }: { onOpenTrace?: (traceId: string) => void }) {
  const { token } = useOperatorAuth();
  const [incident, setIncident] = useState("");
  const [selected, setSelected] = useState("");
  const [rationale, setRationale] = useState("Operator reviewed agent evidence and checkpoint.");

  const status = useQuery({ queryKey: ["agent-status"], queryFn: api.agentStatus, refetchInterval: 6000 });
  const tools = useQuery({ queryKey: ["agent-tools"], queryFn: api.agentTools });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents });
  const sessions = useQuery({ queryKey: ["agent-sessions"], queryFn: api.agentSessions, refetchInterval: 5000 });

  const session =
    sessions.data?.find((s) => s.id === selected) ?? sessions.data?.[0];

  const trajectory = useQuery({
    queryKey: ["agent-trajectory", session?.id],
    queryFn: () => api.agentTrajectory(session!.id),
    enabled: Boolean(session?.id),
    refetchInterval: 4000,
  });

  const start = useMutation({
    mutationFn: () => api.agentStart(incident, token),
    onSuccess: (created) => {
      setSelected(created.id);
      void sessions.refetch();
    },
  });

  const respond = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "approve" | "reject" | "cancel" }) =>
      action === "cancel"
        ? api.agentCancel(session!.id, { version: session!.version, rationale }, token)
        : api.agentReview(
            id,
            { session_id: session!.id, version: session!.version, action, rationale },
            token,
          ),
    onSuccess: () => {
      void sessions.refetch();
      void trajectory.refetch();
    },
  });

  const prov = status.data?.providers.primary;
  const fallback = status.data?.providers.fallback;
  const rl = status.data?.providers.rate_limit;
  const events: AgentEvent[] = trajectory.data ?? [];

  const tokenChartData = session
    ? [
        { name: "Actual In", value: session.usage.actual_input_tokens ?? 0 },
        { name: "Actual Out", value: session.usage.actual_output_tokens ?? 0 },
        { name: "Estimated In", value: session.usage.estimated_input_tokens ?? 0 },
        { name: "Reserved Out", value: session.usage.reserved_output_tokens ?? 0 },
      ]
    : [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Agent Observatory"
        subtitle="Bounded multi-step tool execution telemetry separating provider-reported tokens from estimates and deterministic rules turns. Private chain-of-thought is never exposed."
        actions={!token ? <OperatorTokenBar compact /> : undefined}
      />

      {/* Provider & Budget Metrics */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="Primary Provider"
          value={prov ? `${prov.provider}` : "rules"}
          hint={`${prov?.model ?? "deterministic"} · ${prov?.status ?? "unknown"}`}
          tone={prov?.status === "operational" ? "success" : "warning"}
        />
        <MetricCard
          label="Fallback Policy"
          value={fallback?.provider ?? "rules"}
          hint={`Status: ${fallback?.status ?? "available"}`}
          tone="info"
        />
        <MetricCard
          label="Active & Total Sessions"
          value={sessions.data?.length ?? 0}
          hint={`${sessions.data?.filter((s) => s.checkpoint?.status === "pending").length ?? 0} waiting checkpoint`}
        />
        <MetricCard
          label="Shared Rate Limit (TPM / RPM)"
          value={rl ? `${rl.tpm.used}/${rl.tpm.limit}` : "N/A"}
          hint={rl ? `RPM ${rl.rpm.used}/${rl.rpm.limit}${rl.throttled ? " · THROTTLED" : ""}` : "Offline / rules"}
          tone={rl?.throttled ? "warning" : "neutral"}
        />
      </div>

      {/* Start Bounded Investigation */}
      <Panel dense title="Launch Bounded Investigation Session">
        <div className="flex flex-wrap items-end gap-3 text-xs">
          <label className="grid gap-1 text-ink-secondary">
            Target Incident
            <select
              aria-label="Incident for agent"
              value={incident}
              onChange={(e) => setIncident(e.target.value)}
              className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
            >
              <option value="">Choose incident…</option>
              {(incidents.data ?? []).map((inc) => (
                <option key={inc.id} value={inc.id}>
                  {inc.severity} · {inc.service} · {inc.id.slice(-8)}
                </option>
              ))}
            </select>
          </label>
          <Button
            variant="primary"
            size="sm"
            disabled={!token || !incident || start.isPending}
            loading={start.isPending}
            onClick={() => start.mutate()}
          >
            Start Agent Session
          </Button>
        </div>
        {start.isError && <div className="mt-2"><ErrorState error={start.error} /></div>}
      </Panel>

      {/* Session Inspector */}
      <div className="grid gap-5 xl:grid-cols-12">
        <Panel dense className="xl:col-span-4" title={`Sessions (${sessions.data?.length ?? 0})`}>
          {sessions.isPending ? (
            <SkeletonBlock rows={4} />
          ) : (sessions.data ?? []).length === 0 ? (
            <EmptyState title="No agent sessions recorded" description="Launch Scenario I, Q, or R in Scenario Lab." />
          ) : (
            <div className="max-h-[520px] space-y-2 overflow-y-auto">
              {(sessions.data ?? []).map((s: AgentSession) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setSelected(s.id)}
                  className={`w-full rounded-md border p-3 text-left text-xs transition ${
                    session?.id === s.id
                      ? "border-brand/50 bg-brand-soft/30"
                      : "border-border-subtle bg-surface-elevated hover:border-border-strong"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-ink-primary">{s.id.slice(0, 14)}…</span>
                    <StatusPill status={s.state} />
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[11px] text-ink-secondary">
                    <span>{s.provider ?? "rules"}{s.using_fallback ? " (fallback)" : ""}</span>
                    <span className="font-mono">{s.usage.actual_total_tokens ?? 0} tok</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </Panel>

        <div className="space-y-5 xl:col-span-8">
          {!session ? (
            <Panel dense title="Session Details">
              <EmptyState title="Select a session" description="Choose a session on the left to inspect token accounting and step trajectory." />
            </Panel>
          ) : (
            <>
              <Panel
                dense
                title="Token Accounting & Execution Budget"
                subtitle="Provider-reported tokens are kept strictly separate from heuristic estimates and reservations."
                aside={<StatusPill status={session.state} />}
              >
                <div className="grid gap-4 md:grid-cols-2 text-xs">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <IdBadge id={session.id} keep={12} />
                      <span className="font-mono text-ink-secondary">
                        {session.provider ?? "rules"}{session.model ? `/${session.model}` : ""}
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                        <div className="text-ink-muted">Steps / Tool calls</div>
                        <div className="mt-0.5 font-mono font-semibold text-ink-primary">
                          {session.usage.steps ?? 0} / {session.limits.steps ?? 12} steps · {session.usage.tool_calls ?? 0} tools
                        </div>
                      </div>
                      <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                        <div className="text-ink-muted">Guard Rejections</div>
                        <div className="mt-0.5 font-mono font-semibold text-ink-primary">
                          {session.usage.errors ?? 0} errors · {(session.usage.rate_limited_events ?? 0)} rate limits
                        </div>
                      </div>
                    </div>
                    {session.reason && (
                      <p className="rounded border border-border-subtle bg-surface-elevated p-2 font-mono text-[11px] text-ink-secondary">
                        Outcome reason: {formatHumanLabel(session.reason)}
                      </p>
                    )}
                    {session.checkpoint?.status === "pending" && (
                      <div className="space-y-2 rounded border border-amber-500/35 bg-amber-500/10 p-3">
                        <div className="font-semibold text-tone-warning">Human Checkpoint Waiting</div>
                        <input
                          type="text"
                          value={rationale}
                          onChange={(e) => setRationale(e.target.value)}
                          className="w-full rounded border border-border-subtle bg-canvas px-2.5 py-1 text-xs text-ink-primary"
                        />
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="primary"
                            disabled={!token || respond.isPending}
                            onClick={() => respond.mutate({ id: session.checkpoint!.id, action: "approve" })}
                          >
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="danger"
                            disabled={!token || respond.isPending}
                            onClick={() => respond.mutate({ id: session.checkpoint!.id, action: "reject" })}
                          >
                            Reject
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="h-44 w-full" aria-label="Agent token accounting chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={tokenChartData}>
                        <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
                        <XAxis dataKey="name" tick={{ fontSize: 10, fill: "var(--text-muted)" }} />
                        <YAxis tick={{ fontSize: 10, fill: "var(--text-muted)" }} width={46} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--bg-surface)",
                            borderColor: "var(--border-subtle)",
                            fontSize: "11px",
                          }}
                        />
                        <Bar dataKey="value" fill="var(--brand)" radius={[3, 3, 0, 0]} isAnimationActive={false} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </Panel>

              <Panel dense title={`Execution Trajectory (${events.length} events)`}>
                <div className="space-y-2 text-xs">
                  {events.map((evt) => (
                    <details
                      key={`${evt.version}-${evt.kind}`}
                      className="rounded-md border border-border-subtle bg-surface-elevated p-3"
                    >
                      <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-ink-muted">
                            {evt.step ? `Step ${evt.step}` : `#${evt.version}`}
                          </span>
                          <span className="font-mono font-semibold text-ink-primary">
                            {formatHumanLabel(evt.tool ?? evt.kind)}
                          </span>
                          {evt.provider && <StatusPill status={evt.provider} tone="info" />}
                          {evt.rejected && <StatusPill status="rejected" tone="danger" />}
                          {evt.suspicious_evidence && <StatusPill status="SUSPICIOUS_FLAGGED" tone="warning" />}
                        </div>
                        <div className="flex items-center gap-2">
                          {evt.trace_id && onOpenTrace && (
                            <button
                              type="button"
                              onClick={(e) => {
                                e.preventDefault();
                                onOpenTrace(evt.trace_id!);
                              }}
                              className="font-mono text-brand hover:underline"
                            >
                              Trace ↗
                            </button>
                          )}
                          <span className="font-mono text-[10px] text-ink-muted">{formatBst(evt.at)}</span>
                        </div>
                      </summary>
                      <div className="mt-2.5 space-y-2 border-t border-border-subtle pt-2 font-mono text-[11px]">
                        {evt.reason && <div className="text-tone-warning">Reason: {evt.reason}</div>}
                        {evt.arguments !== undefined && (
                          <div>
                            <div className="text-ink-muted">Sanitized Arguments:</div>
                            <pre className="overflow-x-auto rounded bg-canvas p-2 text-ink-primary">
                              {JSON.stringify(evt.arguments, null, 2)}
                            </pre>
                          </div>
                        )}
                        {evt.result !== undefined && (
                          <div>
                            <div className="text-ink-muted">Sanitized Result:</div>
                            <pre className="max-h-48 overflow-auto rounded bg-canvas p-2 text-ink-primary">
                              {JSON.stringify(evt.result, null, 2)}
                            </pre>
                          </div>
                        )}
                      </div>
                    </details>
                  ))}
                </div>
              </Panel>
            </>
          )}

          {tools.data && (
            <Panel dense title={`Allowlisted Agent Tool Registry (${tools.data.items.length})`}>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 text-xs">
                {tools.data.items.map((t) => (
                  <div key={t.name} className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-brand">{t.name}</span>
                      <span className="font-mono text-[10px] text-ink-muted">{t.minimum_autonomy} · {t.side_effect}</span>
                    </div>
                    <p className="mt-0.5 text-[11px] text-ink-secondary">{t.purpose}</p>
                  </div>
                ))}
              </div>
            </Panel>
          )}
        </div>
      </div>
    </div>
  );
}
