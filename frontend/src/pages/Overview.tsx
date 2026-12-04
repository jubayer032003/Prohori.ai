import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { StatusPill } from "../components/ui/StatusPill";

const bst = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

export function Overview({
  onOpenScenarioLab,
  onOpenRun,
}: {
  onOpenScenarioLab: () => void;
  onOpenRun: (runId: string) => void;
}) {
  const status = useQuery({ queryKey: ["status"], queryFn: api.status, retry: 1 });
  const services = useQuery({ queryKey: ["services"], queryFn: api.services, retry: 1 });
  const slo = useQuery({ queryKey: ["slo"], queryFn: api.slo, retry: 1 });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents, refetchInterval: 6000, retry: 1 });
  const readiness = useQuery({
    queryKey: ["scenario-lab-readiness"],
    queryFn: api.scenarioLabReadiness,
    refetchInterval: 8000,
    retry: 1,
  });
  const agentStatus = useQuery({ queryKey: ["agent-status"], queryFn: api.agentStatus, refetchInterval: 6000, retry: 1 });
  const runs = useQuery({ queryKey: ["scenario-lab-runs"], queryFn: api.scenarioLabRuns, refetchInterval: 5000, retry: 1 });
  const telemetryStatus = useQuery({
    queryKey: ["telemetry-status"],
    queryFn: api.telemetryStatus,
    refetchInterval: 10000,
    retry: 1,
  });
  const [serviceId, setServiceId] = useState("gateway-edge");
  const [signal, setSignal] = useState<"metrics" | "logs" | "traces">("metrics");
  const telemetry = useQuery({
    queryKey: ["telemetry", signal, serviceId],
    queryFn: () => api.telemetry(signal, serviceId),
    refetchInterval: 10000,
    retry: 1,
  });

  const activeIncidents = (incidents.data ?? []).filter((i) => i.status !== "RESOLVED").length;
  const rd = readiness.data;
  const ctrl = agentStatus.data?.controls;
  const prov = agentStatus.data?.providers.primary;
  const isUnavailable = status.isError || services.isError || slo.isError;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-emerald-500/30 bg-emerald-950/15 p-5">
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.18em] text-emerald-400">
            PROHORI.AI · Observe. Reason. Protect.
          </p>
          <h1 className="mt-1 text-2xl font-semibold text-white">
            Kolapata Pay Incident Intelligence Console
          </h1>
          <p className="mt-1 max-w-2xl text-sm text-slate-400">
            Launch executable scenarios A–R, inspect linked metrics/logs/traces, review AI
            investigations, enforce deterministic safety guards, and verify recovery.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenScenarioLab}
          className="rounded-lg bg-emerald-500 px-5 py-3 text-sm font-semibold text-slate-950 shadow hover:bg-emerald-400"
        >
          Open Scenario Lab
        </button>
      </div>

      {isUnavailable && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          Backend data is unavailable. Run <code>scripts/start-demo.ps1</code> or start Docker Compose.
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <MetricCard label="Active Incidents" value={String(activeIncidents)} />
        <MetricCard
          label="Monitored Services"
          value={services.data ? String(services.data.length) : "—"}
        />
        <MetricCard
          label="Current Provider"
          value={prov ? `${prov.provider}` : "—"}
        />
        <MetricCard label="Autonomy" value={ctrl?.effective_autonomy ?? "L0"} />
        <MetricCard
          label="Platform Health"
          value={
            rd
              ? rd.backend_ready && rd.worker.status === "healthy"
                ? "Healthy"
                : "Degraded"
              : "Checking"
          }
        />
      </div>

      <Panel
        title="Recent Scenario Runs"
        aside={
          <button
            type="button"
            onClick={onOpenScenarioLab}
            className="text-xs text-emerald-300 underline hover:text-emerald-200"
          >
            All scenarios A–R →
          </button>
        }
      >
        {!runs.data?.length ? (
          <p className="text-sm text-slate-500">
            No Scenario Lab runs yet. Click <strong>Open Scenario Lab</strong> to launch Scenario A
            or any scenario A–R.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Scenario</th>
                  <th className="py-2 pr-3">Run ID</th>
                  <th className="py-2 pr-3">Mode</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Incident</th>
                  <th className="py-2 pr-3">Started (BST)</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {runs.data.slice(0, 6).map((run) => (
                  <tr key={run.id}>
                    <td className="py-2 pr-3 font-mono font-bold text-white">{run.scenario_id}</td>
                    <td className="py-2 pr-3 font-mono text-slate-400">{run.id}</td>
                    <td className="py-2 pr-3 text-slate-300">{run.reasoning_mode}</td>
                    <td className="py-2 pr-3">
                      <StatusPill status={run.status} />
                    </td>
                    <td className="py-2 pr-3 font-mono text-slate-400">
                      {run.incident_id ?? "—"}
                    </td>
                    <td className="py-2 pr-3 text-slate-400">{bst(run.created_at)}</td>
                    <td className="py-2">
                      <button
                        type="button"
                        onClick={() => onOpenRun(run.id)}
                        className="text-sky-300 underline hover:text-sky-200"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Panel
        title="Telemetry Topology"
        aside={
          <span className="font-mono text-xs text-slate-500">
            OTLP → Collector → Prometheus / Loki / Tempo
          </span>
        }
      >
        <div className="grid gap-3 sm:grid-cols-4">
          {Object.entries(telemetryStatus.data?.components ?? {}).map(([name, component]) => (
            <div key={name} className="rounded-lg border border-slate-800 bg-slate-950/40 p-4">
              <div className="text-xs uppercase tracking-wide text-slate-500">{name}</div>
              <div className="mt-2">
                <StatusPill status={component.status} />
              </div>
            </div>
          ))}
          {!telemetryStatus.data && (
            <div className="py-4 text-sm text-slate-500">Checking signal stores…</div>
          )}
        </div>
      </Panel>

      <div className="grid gap-6 xl:grid-cols-2">
        <Panel
          title="Signal Explorer"
          aside={<span className="font-mono text-xs text-slate-500">bounded 15-minute window</span>}
        >
          <div className="mb-3 flex flex-wrap gap-2">
            <select
              aria-label="Service"
              value={serviceId}
              onChange={(event) => setServiceId(event.target.value)}
              className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-300"
            >
              {(services.data ?? []).map((service) => (
                <option key={service.id} value={service.id}>
                  {service.id}
                </option>
              ))}
            </select>
            {(["metrics", "logs", "traces"] as const).map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setSignal(value)}
                className={`rounded px-3 py-1.5 text-xs uppercase ${
                  signal === value
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-slate-900 text-slate-500"
                }`}
              >
                {value}
              </button>
            ))}
          </div>
          {telemetry.data?.items.length ? (
            <pre className="max-h-56 overflow-auto rounded bg-slate-950 p-3 text-xs text-slate-400">
              {JSON.stringify(telemetry.data.items, null, 2)}
            </pre>
          ) : (
            <p className="py-6 text-center text-xs text-slate-500">
              {telemetry.isPending
                ? "Querying selected provider…"
                : "No matching evidence in this window."}
            </p>
          )}
        </Panel>

        <Panel
          title="Kolapata Pay Service Directory"
          aside={
            <span className="font-mono text-xs text-slate-500">
              {services.data?.length ?? 0} services
            </span>
          }
        >
          {services.data?.length ? (
            <div className="divide-y divide-slate-800">
              {services.data.map((service) => (
                <div
                  key={service.id}
                  className="grid grid-cols-[1fr_auto] gap-4 py-2.5 first:pt-0 last:pb-0"
                >
                  <div>
                    <div className="text-sm font-medium text-slate-200">{service.name}</div>
                    <div className="font-mono text-xs text-slate-500">
                      {service.id} · {service.owning_team}
                    </div>
                  </div>
                  <span
                    className={`self-center rounded px-2 py-1 text-[10px] uppercase ${
                      service.edge_path
                        ? "bg-emerald-500/10 text-emerald-300"
                        : "bg-slate-800 text-slate-400"
                    }`}
                  >
                    {service.edge_path ? "Edge path" : "Internal"}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-6 text-center text-xs text-slate-500">No services seeded.</p>
          )}
        </Panel>
      </div>
    </div>
  );
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-surface-900 p-4">
      <div className="text-[11px] uppercase tracking-wider text-slate-500">{label}</div>
      <div className="mt-2 font-mono text-xl font-semibold text-white">{value}</div>
    </div>
  );
}
