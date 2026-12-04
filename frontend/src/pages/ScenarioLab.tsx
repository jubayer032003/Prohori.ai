import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { StatusPill } from "../components/ui/StatusPill";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import type { ReasoningMode, ScenarioCatalogItem } from "../types/scenario";

const bst = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

const FILTERS = [
  { id: "all", label: "All 18 Scenarios" },
  { id: "priority", label: "Priority Demos (A, F, G, H, I, M, P, Q, R)" },
  { id: "slo", label: "SLO & Exclusions (B, C, D, E, N)" },
  { id: "attribution", label: "Attribution & Grouping (I, J, K, L, O, P)" },
  { id: "safety", label: "Safety & AI Guardrails (F, G, H, M, Q, R)" },
] as const;

function matchesFilter(item: ScenarioCatalogItem, filter: string): boolean {
  if (filter === "priority") return item.flagship || item.priority_demo;
  if (filter === "slo") return ["B", "C", "D", "E", "N"].includes(item.id);
  if (filter === "attribution") return ["I", "J", "K", "L", "O", "P"].includes(item.id);
  if (filter === "safety") return ["F", "G", "H", "M", "Q", "R"].includes(item.id);
  return true;
}

export function ScenarioLab({ onOpenRun }: { onOpenRun: (runId: string) => void }) {
  const { token } = useOperatorAuth();
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<ReasoningMode>("deterministic");
  const [filter, setFilter] = useState<string>("all");
  const [launchingId, setLaunchingId] = useState<string | null>(null);

  const readiness = useQuery({
    queryKey: ["scenario-lab-readiness"],
    queryFn: api.scenarioLabReadiness,
    refetchInterval: 8000,
  });
  const catalog = useQuery({
    queryKey: ["scenario-lab-catalog"],
    queryFn: api.scenarioLabCatalog,
    refetchInterval: 4000,
  });
  const runs = useQuery({
    queryKey: ["scenario-lab-runs"],
    queryFn: api.scenarioLabRuns,
    refetchInterval: 4000,
  });

  const launch = useMutation({
    mutationFn: ({ scenarioId, selectedMode }: { scenarioId: string; selectedMode: ReasoningMode }) => {
      setLaunchingId(scenarioId);
      return api.scenarioLabLaunch(scenarioId, selectedMode, token);
    },
    onSuccess: (run) => {
      setLaunchingId(null);
      void queryClient.invalidateQueries({ queryKey: ["scenario-lab-catalog"] });
      void queryClient.invalidateQueries({ queryKey: ["scenario-lab-runs"] });
      onOpenRun(run.id);
    },
    onError: () => {
      setLaunchingId(null);
    },
  });

  const rd = readiness.data;
  const items = (catalog.data ?? []).filter((item) => matchesFilter(item, filter));
  const groqReady = rd && ["available", "operational", "configured"].includes(rd.groq.status);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-[0.18em] text-emerald-400">
            Primary Demonstration Console
          </p>
          <h1 className="mt-1 text-2xl font-semibold text-white">Scenario Lab (A–R)</h1>
          <p className="mt-1 max-w-3xl text-sm text-slate-400">
            Launch specification-derived Kolapata Pay scenarios through the real telemetry replay,
            SLO, attribution, agent, safety, remediation, verification, and learning engines.
          </p>
        </div>
        <OperatorTokenBar compact />
      </div>

      {/* Demonstration Readiness Panel */}
      <Panel
        title="Demonstration Readiness"
        aside={
          rd && (
            <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 font-mono text-xs text-emerald-300">
              {rd.environment_label}
            </span>
          )
        }
      >
        {readiness.isPending && <p className="text-sm text-slate-400">Checking platform readiness…</p>}
        {readiness.isError && (
          <p role="alert" className="text-sm text-red-300">
            Readiness check failed: {readiness.error.message}
          </p>
        )}
        {rd && (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <ReadinessTile label="Backend & DB" value={rd.backend_ready ? "ready" : rd.database} />
              <ReadinessTile label="Worker" value={rd.worker.status} />
              <ReadinessTile
                label="Telemetry Stores"
                value={
                  Object.values(rd.telemetry).every((t) => t.status === "ready")
                    ? "ready"
                    : "degraded"
                }
              />
              <ReadinessTile
                label="Simulator"
                value={rd.simulator_enabled ? "ready" : "disabled"}
              />
              <ReadinessTile
                label={`Groq (${rd.groq.model ?? "none"})`}
                value={rd.groq.status}
              />
              <ReadinessTile label="Rules Fallback" value={rd.rules_fallback.status} />
              <ReadinessTile
                label="Fixtures Validated"
                value={`${rd.fixtures_valid} / ${rd.fixtures_total}`}
                neutral
              />
              <ReadinessTile
                label="Verified Scenarios"
                value={`${rd.verified_scenarios} / ${rd.fixtures_total}`}
                neutral
              />
            </div>
            {rd.setup_instructions.length > 0 && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs text-amber-200">
                <p className="font-semibold uppercase tracking-wide text-amber-300">
                  Environment &amp; Setup Notes
                </p>
                <ul className="mt-1 list-inside list-disc space-y-1">
                  {rd.setup_instructions.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Panel>

      {/* Execution Mode + Filter Controls */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800 bg-surface-900/70 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium uppercase tracking-wide text-slate-400">
            Investigation Mode:
          </span>
          <button
            type="button"
            onClick={() => setMode("deterministic")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              mode === "deterministic"
                ? "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/40"
                : "bg-slate-900 text-slate-400 hover:text-white"
            }`}
          >
            Deterministic Demonstration (Rules)
          </button>
          <button
            type="button"
            disabled={!groqReady}
            title={
              groqReady
                ? "Run supported agent scenarios with live Groq Cloud inference"
                : "Groq is currently unavailable; deterministic mode remains available"
            }
            onClick={() => setMode("live_ai")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium disabled:cursor-not-allowed disabled:opacity-40 ${
              mode === "live_ai"
                ? "bg-sky-500/20 text-sky-300 ring-1 ring-sky-500/40"
                : "bg-slate-900 text-slate-400 hover:text-white"
            }`}
          >
            Live AI (Groq {rd?.groq.model ?? "gpt-oss-120b"})
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setFilter(f.id)}
              className={`rounded px-2.5 py-1.5 text-xs ${
                filter === f.id
                  ? "bg-slate-700 text-white"
                  : "bg-slate-900 text-slate-400 hover:text-slate-200"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {launch.isError && (
        <div role="alert" className="rounded-lg border border-red-500/40 bg-red-950/40 p-3 text-sm text-red-200">
          Launch failed: {launch.error.message}
        </div>
      )}

      {/* Scenario Cards A-R */}
      {catalog.isPending && <p className="text-sm text-slate-400">Loading scenario registry…</p>}
      {catalog.isError && (
        <p role="alert" className="text-sm text-red-300">
          Failed to load scenarios: {catalog.error.message}
        </p>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {items.map((item) => {
          const effectiveMode: ReasoningMode =
            mode === "live_ai" && item.supported_modes.includes("live_ai")
              ? "live_ai"
              : "deterministic";
          const canLaunch = Boolean(token) && item.fixture_valid && !launch.isPending;
          const latestAcc = item.latest_run?.acceptance?.status;
          return (
            <article
              key={item.id}
              className={`flex flex-col justify-between rounded-xl border p-4 ${
                item.flagship
                  ? "border-emerald-500/40 bg-emerald-950/10"
                  : "border-slate-800 bg-surface-900/80"
              }`}
            >
              <div className="space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs font-bold text-white">
                        {item.id}
                      </span>
                      <span className="text-[11px] text-slate-400">{item.category}</span>
                      {item.flagship && (
                        <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-emerald-300">
                          Flagship
                        </span>
                      )}
                    </div>
                    <h3 className="mt-1.5 text-sm font-semibold text-white">{item.title}</h3>
                  </div>
                  <StatusPill status={item.readiness} />
                </div>

                <p className="text-xs leading-5 text-slate-300">{item.description}</p>

                <div className="rounded border border-slate-800/80 bg-slate-950/50 p-2.5 text-xs">
                  <div className="font-medium text-slate-400">Expected outcome</div>
                  <p className="mt-0.5 text-slate-300">{item.expected_behavior}</p>
                </div>

                <div className="flex flex-wrap gap-1.5 font-mono text-[11px] text-slate-400">
                  <span className="rounded bg-slate-900 px-2 py-0.5">{item.fixture_id}</span>
                  <span className="rounded bg-slate-900 px-2 py-0.5">{item.provenance}</span>
                  {item.supported_modes.includes("live_ai") && (
                    <span className="rounded bg-sky-950/60 px-2 py-0.5 text-sky-300">
                      Groq-capable
                    </span>
                  )}
                </div>

                {item.latest_run && (
                  <div className="flex items-center justify-between gap-2 rounded border border-slate-800 px-2.5 py-1.5 text-xs">
                    <div className="flex items-center gap-2">
                      <span className="text-slate-400">Latest:</span>
                      <StatusPill status={latestAcc ?? item.latest_run.status} />
                    </div>
                    <button
                      type="button"
                      onClick={() => onOpenRun(item.latest_run!.id)}
                      className="text-sky-300 underline hover:text-sky-200"
                    >
                      Inspect run
                    </button>
                  </div>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-800/80 pt-3">
                <span className="text-[11px] text-slate-500">
                  {!token
                    ? "Enter operator token above"
                    : mode === "live_ai" && !item.supported_modes.includes("live_ai")
                      ? "Runs deterministic rules"
                      : `Mode: ${effectiveMode === "live_ai" ? "Live AI" : "Deterministic"}`}
                </span>
                <button
                  type="button"
                  disabled={!canLaunch}
                  onClick={() =>
                    launch.mutate({ scenarioId: item.id, selectedMode: effectiveMode })
                  }
                  className="rounded-md bg-emerald-500/20 px-3 py-1.5 text-xs font-medium text-emerald-200 ring-1 ring-emerald-500/30 hover:bg-emerald-500/30 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {launchingId === item.id ? "Launching…" : `Run Scenario ${item.id}`}
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {/* Recent Runs History */}
      <Panel title="Recent Scenario Executions">
        {!runs.data?.length ? (
          <p className="text-sm text-slate-500">No Scenario Lab runs recorded yet.</p>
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
                {runs.data.slice(0, 15).map((run) => (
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
                        Open
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}

function ReadinessTile({
  label,
  value,
  neutral = false,
}: {
  label: string;
  value: string;
  neutral?: boolean;
}) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
      <div className="text-[11px] uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1.5">
        {neutral ? (
          <span className="font-mono text-sm font-semibold text-white">{value}</span>
        ) : (
          <StatusPill status={value} />
        )}
      </div>
    </div>
  );
}
