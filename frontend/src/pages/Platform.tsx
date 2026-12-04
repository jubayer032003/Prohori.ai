import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";

export interface PlatformHealth {
  database: string;
  load_balancer: string;
  replicas: Record<string, string>;
  worker: { status: string; heartbeat_age_seconds: number | null };
  telemetry: Record<string, { status: string }>;
  queue: Record<string, number | string | null> | null;
  reasoning: { provider: string; status: string };
  simulator: string;
  slo: { target: number; measured: number | null; coverage: number | null; eligible: number | null; history: string; burn: number | null; error_budget_remaining: number | null };
  alerts: { name: string; state: string; active_since: string | null; runbook: string | null }[] | null;
}

export interface AlertGroups {
  groups: { primary: string; dependency: string; status: string; members: { incident: string; service: string; evidence: string[] }[] }[];
  ungrouped: { incident: string; association: string }[];
  more: boolean;
}

const percent = (value: number | null) => value == null ? "Unavailable" : (100 * value).toFixed(2) + "%";
const age = (value: number | string | null | undefined) => typeof value === "number" ? Math.max(0, Math.round(value)) + "s" : "Unavailable";

export function Platform() {
  const health = useQuery({ queryKey: ["platform-health"], queryFn: api.platformHealth, refetchInterval: 10000 });
  const groups = useQuery({ queryKey: ["platform-alert-groups"], queryFn: api.platformAlertGroups, refetchInterval: 15000 });
  const data = health.data;
  return <section id="platform" className="mt-10 scroll-mt-8">
    <Panel title="Platform health">
      {health.isError && <p role="alert" className="text-amber-200">The platform health endpoint is unavailable.</p>}
      {!data && !health.isError && <p>Loading platform health…</p>}
      {data && !health.isError && <div className="grid gap-4 text-sm lg:grid-cols-3">
        <div>
          <h3 className="text-white font-medium mb-2">Components</h3>
          <dl className="grid grid-cols-[1fr_auto] gap-1">
            {Object.entries({
              "Load balancer": data.load_balancer, ...data.replicas, PostgreSQL: data.database,
              Worker: data.worker.status, ...Object.fromEntries(Object.entries(data.telemetry).map(([name, status]) => [name, status.status])),
              [data.reasoning.provider]: data.reasoning.status, Simulator: data.simulator,
            }).map(([name, status]) => <div key={name} className="contents"><dt>{name}</dt><dd>{status}</dd></div>)}
          </dl>
        </div>
        <div>
          <h3 className="text-white font-medium mb-2">Worker and notifications</h3>
          <p>Heartbeat age {age(data.worker.heartbeat_age_seconds)}</p>
          {data.queue ? <>
            <p>Evaluations {data.queue.jobs_pending} pending · {data.queue.jobs_running} running · {data.queue.jobs_failed} failed</p>
            <p>Notifications {data.queue.outbox_pending} pending · {data.queue.outbox_delivered} delivered · {data.queue.outbox_failed} failed</p>
            <p>Observation freshness {typeof data.queue.ingested === "number" ? age(Date.now() / 1000 - data.queue.ingested) : "Unavailable"}</p>
            <p>Latest evaluation {typeof data.queue.evaluated === "number" ? age(Date.now() / 1000 - data.queue.evaluated) : "Unavailable"}</p>
            <p>Oldest pending {age(data.queue.outbox_oldest_age_seconds)} · {data.queue.outbox_retries} retries</p>
          </> : <p>Shared queue state unavailable.</p>}
        </div>
        <div>
          <h3 className="text-white font-medium mb-2">API availability</h3>
          <p>Objective {percent(data.slo.target)} · observed {percent(data.slo.measured)}</p>
          <p>One-hour coverage {percent(data.slo.coverage)} · {data.slo.history} history</p>
          <p>{data.slo.eligible ?? "Unknown"} eligible readiness probes</p>
          <p>Budget remaining {percent(data.slo.error_budget_remaining)}</p>
          <h3 className="mt-4 mb-2 text-white font-medium">Alerts</h3>
          {data.alerts ? <ul className="space-y-1">{data.alerts.map((alert) => <li key={alert.name}>{alert.name} · {alert.state}{alert.active_since && <span className="block text-xs">{new Date(alert.active_since).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" })} BST</span>}</li>)}</ul> : <p>Alert state unavailable.</p>}
        </div>
      </div>}
      <div className="mt-5 text-sm">
        <h3 className="mb-2 font-medium text-white">Shared confirmed causes</h3>
        {groups.isError && <p>Alert grouping unavailable.</p>}
        {groups.data?.groups.length === 0 && <p>No linked incidents with a confirmed common cause in the past hour.</p>}
        {groups.data?.groups.map((group) => <div key={group.primary} className="mb-2 rounded border border-slate-700 p-2">
          <p>{group.dependency}</p>
          <ul className="space-y-1">{group.members.map((member) => <li key={member.incident}>
            <a href={`?incident=${encodeURIComponent(member.incident)}#investigations`} className="underline">{member.service}</a>
            {" · "}{member.incident === group.primary ? "Primary" : "Related"} · {member.evidence.length} evidence references
          </li>)}</ul>
        </div>)}
        {!!groups.data?.ungrouped.length && <p>{groups.data.ungrouped.length} recent incidents remain separate in the incident inbox.</p>}
      </div>
    </Panel>
  </section>;
}
