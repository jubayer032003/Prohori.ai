import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { StatusPill } from "../components/ui/StatusPill";

export function Overview() {
  const status = useQuery({ queryKey: ["status"], queryFn: api.status, retry: 1 });
  const services = useQuery({ queryKey: ["services"], queryFn: api.services, retry: 1 });
  const slo = useQuery({ queryKey: ["slo"], queryFn: api.slo, retry: 1 });
  const isUnavailable = status.isError || services.isError || slo.isError;

  return (
    <div className="space-y-6">
      <div>
        <p className="mb-2 font-mono text-xs uppercase tracking-[0.18em] text-emerald-400">System overview</p>
        <h1 className="text-2xl font-semibold text-white lg:text-3xl">Incident intelligence, grounded in evidence.</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">Autonomous Incident Intelligence &amp; Safe Remediation. This foundation reports only connected, persisted state; operational analysis arrives in later phases.</p>
      </div>

      {isUnavailable && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">Backend data is unavailable. Start PostgreSQL, run migrations and seed the service directory.</div>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        <Metric label="Backend connectivity" value={status.isPending ? "Checking" : status.isError ? "Unavailable" : "Connected"} tone={status.isError ? "amber" : "emerald"} />
        <Metric label="Database readiness" value={status.data?.components.database ?? "Checking"} tone={status.data?.components.database === "ready" ? "emerald" : "amber"} />
        <Metric label="Persisted services" value={services.data ? String(services.data.length) : "—"} tone="neutral" />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.3fr_1fr]">
        <Panel title="Service directory" aside={<span className="font-mono text-xs text-slate-500">{services.data?.length ?? 0} records</span>}>
          {services.isPending ? <Empty label="Loading persisted services…" /> : services.data?.length ? (
            <div className="divide-y divide-slate-800">
              {services.data.map((service) => (
                <div key={service.id} className="grid grid-cols-[1fr_auto] gap-4 py-3 first:pt-0 last:pb-0">
                  <div><div className="text-sm font-medium text-slate-200">{service.name}</div><div className="mt-1 font-mono text-xs text-slate-600">{service.id} · {service.owning_team}</div></div>
                  <span className={`self-center rounded px-2 py-1 text-[10px] uppercase ${service.edge_path ? "bg-emerald-500/10 text-emerald-300" : "bg-slate-800 text-slate-500"}`}>{service.edge_path ? "Edge path" : "Internal"}</span>
                </div>
              ))}
            </div>
          ) : <Empty label="No services have been seeded." />}
        </Panel>

        <div className="space-y-6">
          <Panel title="Active SLO policy">
            {slo.data ? <dl className="grid grid-cols-2 gap-5"><Data label="Target" value={`${(slo.data.target * 100).toFixed(1)}%`} /><Data label="Budget window" value={`${slo.data.error_budget_window_days} days`} /><Data label="Burn tiers" value={String(slo.data.burn_rate_tiers.length)} /><Data label="Exclusions" value={String(slo.data.exclusions.length)} /></dl> : <Empty label="Configuration unavailable." />}
          </Panel>
          <Panel title="Implementation status">
            <div className="space-y-3">
              {Object.entries(status.data?.components ?? {}).map(([name, value]) => <div key={name} className="flex items-center justify-between gap-4"><span className="text-sm capitalize text-slate-400">{name}</span><StatusPill status={value} /></div>)}
              {!status.data && <Empty label="Status unavailable." />}
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}

function Metric({ label, value, tone }: { label: string; value: string; tone: "emerald" | "amber" | "neutral" }) {
  const color = tone === "emerald" ? "text-emerald-300" : tone === "amber" ? "text-amber-300" : "text-white";
  return <div className="rounded-xl border border-slate-800 bg-surface-900 p-5"><div className="text-xs uppercase tracking-[0.12em] text-slate-600">{label}</div><div className={`mt-3 font-mono text-xl ${color}`}>{value}</div></div>;
}

function Data({ label, value }: { label: string; value: string }) { return <div><dt className="text-xs text-slate-600">{label}</dt><dd className="mt-1 font-mono text-sm text-slate-200">{value}</dd></div>; }
function Empty({ label }: { label: string }) { return <div className="py-8 text-center text-sm text-slate-600">{label}</div>; }
