import type { PropsWithChildren } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { useOperatorAuth } from "../context/operatorAuthContext";

export type NavKey =
  | "overview"
  | "scenario-lab"
  | "incidents"
  | "reliability"
  | "investigation"
  | "safety"
  | "remediation"
  | "platform"
  | "settings";

const SIDEBAR_ITEMS: Array<{ key: NavKey; label: string }> = [
  { key: "overview", label: "Overview" },
  { key: "scenario-lab", label: "Scenario Lab" },
  { key: "incidents", label: "Incidents" },
  { key: "reliability", label: "Reliability" },
  { key: "investigation", label: "AI Investigation" },
  { key: "safety", label: "Safety" },
  { key: "remediation", label: "Remediation" },
  { key: "platform", label: "Platform Health" },
  { key: "settings", label: "Settings" },
];

export function AppShell({
  activeNav,
  onNavigate,
  children,
}: PropsWithChildren<{ activeNav: NavKey; onNavigate: (nav: NavKey) => void }>) {
  const { token } = useOperatorAuth();
  const queryClient = useQueryClient();
  const readiness = useQuery({
    queryKey: ["scenario-lab-readiness"],
    queryFn: api.scenarioLabReadiness,
    refetchInterval: 10000,
    retry: 1,
  });
  const agentStatus = useQuery({
    queryKey: ["agent-status"],
    queryFn: api.agentStatus,
    refetchInterval: 6000,
    retry: 1,
  });

  const killSwitch = useMutation({
    mutationFn: () => {
      const stopped = agentStatus.data!.controls.stopped;
      return api.agentControls(
        stopped ? "kill-switch/deactivate" : "kill-switch/activate",
        { version: agentStatus.data!.controls.version },
        token,
      );
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["agent-status"] });
      void queryClient.invalidateQueries({ queryKey: ["scenario-lab-readiness"] });
    },
  });

  const rd = readiness.data;
  const ctrl = agentStatus.data?.controls;
  const prov = agentStatus.data?.providers.primary;
  const healthOk = Boolean(rd?.backend_ready && rd?.worker.status === "healthy");
  const healthLabel = readiness.isError
    ? "Unavailable"
    : !rd
      ? "Checking"
      : healthOk
        ? "Healthy"
        : "Degraded";

  return (
    <div className="min-h-screen bg-surface-950 text-slate-300">
      <aside className="fixed inset-y-0 hidden w-60 border-r border-slate-800 bg-surface-900 lg:flex lg:flex-col">
        <div className="border-b border-slate-800 px-5 py-5">
          <button
            type="button"
            onClick={() => onNavigate("overview")}
            className="flex items-center gap-3 text-left"
          >
            <span className="grid size-9 place-items-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 font-bold text-emerald-300">
              P
            </span>
            <div>
              <div className="font-semibold tracking-[0.12em] text-white">PROHORI.AI</div>
              <div className="text-[10px] uppercase tracking-[0.16em] text-emerald-400">
                Observe · Reason · Protect
              </div>
            </div>
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {SIDEBAR_ITEMS.map((item) => {
            const active = activeNav === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => onNavigate(item.key)}
                className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm transition ${
                  active
                    ? "bg-emerald-500/15 font-medium text-emerald-200 ring-1 ring-emerald-500/30"
                    : "text-slate-400 hover:bg-slate-800/70 hover:text-white"
                }`}
              >
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-4 text-[11px] text-slate-500">
          Kolapata Pay Mesh · Demo Console
        </div>
      </aside>

      <main className="lg:pl-60">
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-surface-950/95 px-5 py-3 backdrop-blur lg:px-8">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-semibold tracking-[0.1em] text-white lg:hidden">
              PROHORI.AI
            </span>
            <span
              className={`rounded px-2 py-0.5 font-mono text-[11px] font-semibold uppercase ${
                rd?.simulator_enabled
                  ? "border border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  : "border border-slate-700 bg-slate-800 text-slate-300"
              }`}
            >
              {rd?.environment_label ?? "CONNECTING"}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs">
            <div className="rounded border border-slate-800 bg-surface-900 px-2.5 py-1">
              <span className="text-slate-500">Provider:</span>{" "}
              <span className="font-mono text-white">
                {prov ? `${prov.provider}${prov.model ? `/${prov.model}` : ""}` : "—"}
              </span>
            </div>
            <div className="rounded border border-slate-800 bg-surface-900 px-2.5 py-1">
              <span className="text-slate-500">Autonomy:</span>{" "}
              <span className="font-mono text-white">{ctrl?.effective_autonomy ?? "L0"}</span>
            </div>
            <div className="rounded border border-slate-800 bg-surface-900 px-2.5 py-1">
              <span className="text-slate-500">Health:</span>{" "}
              <span
                className={`font-mono ${
                  healthLabel === "Healthy"
                    ? "text-emerald-300"
                    : healthLabel === "Unavailable"
                      ? "text-red-300"
                      : "text-amber-300"
                }`}
              >
                {healthLabel}
              </span>
            </div>
            <button
              type="button"
              disabled={!token || !ctrl || killSwitch.isPending}
              title={
                token
                  ? "Toggle global emergency stop (forces effective L0)"
                  : "Enter operator token in Scenario Lab or Settings to toggle Emergency Stop"
              }
              onClick={() => killSwitch.mutate()}
              className={`rounded border px-2.5 py-1 font-medium disabled:cursor-not-allowed disabled:opacity-40 ${
                ctrl?.stopped
                  ? "border-amber-500/50 bg-amber-950/60 text-amber-200"
                  : "border-red-500/50 bg-red-950/60 text-red-200 hover:bg-red-900/60"
              }`}
            >
              {ctrl?.stopped ? "Release Emergency Stop" : "Emergency Stop"}
            </button>
          </div>
        </header>

        {/* Mobile navigation bar */}
        <div className="flex gap-1 overflow-x-auto border-b border-slate-800 px-4 py-2 lg:hidden">
          {SIDEBAR_ITEMS.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => onNavigate(item.key)}
              className={`shrink-0 rounded px-2.5 py-1 text-xs ${
                activeNav === item.key ? "bg-emerald-500/20 text-emerald-200" : "text-slate-400"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="mx-auto max-w-7xl p-5 lg:p-8">{children}</div>
      </main>
    </div>
  );
}
