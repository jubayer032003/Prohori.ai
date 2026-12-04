import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, Play, RotateCcw, Search, Sparkles, Terminal } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { ErrorState, PageHeader, ProvenanceBadge, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBstShort } from "../lib/format";
import type { ReasoningMode } from "../types/scenario";

const CATEGORIES = [
  "All",
  "SLO & Exclusions",
  "Causal Investigation",
  "Safety & Governance",
  "Verification & Recovery",
  "AI Guardrails",
];

const CATEGORY_DISPLAY: Record<string, string> = {
  All: "All Scenarios (A–R)",
  "SLO & Exclusions": "SLO & Reliability",
  "Causal Investigation": "Causal Investigation",
  "Safety & Governance": "Safety & Governance",
  "Verification & Recovery": "Remediation & Recovery",
  "AI Guardrails": "AI Security & Resilience",
};

export function ScenarioLab({
  onOpenRun,
  onOpenIncident,
}: {
  onOpenRun: (runId: string) => void;
  onOpenIncident: (incidentId: string) => void;
}) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const queryClient = useQueryClient();

  const [category, setCategory] = useState("All");
  const [search, setSearch] = useState("");
  const [mode, setMode] = useState<ReasoningMode>("deterministic");
  const [launchingId, setLaunchingId] = useState<string | null>(null);
  const [launchError, setLaunchError] = useState<string | null>(null);

  const readiness = useQuery({
    queryKey: ["scenario-lab-readiness"],
    queryFn: api.scenarioLabReadiness,
    refetchInterval: 10000,
  });
  const catalog = useQuery({
    queryKey: ["scenario-lab-catalog"],
    queryFn: api.scenarioLabCatalog,
    refetchInterval: 8000,
  });
  const runs = useQuery({
    queryKey: ["scenario-lab-runs"],
    queryFn: api.scenarioLabRuns,
    refetchInterval: 5000,
  });

  const launchMutation = useMutation({
    mutationFn: ({ scenarioId, reasoningMode }: { scenarioId: string; reasoningMode: ReasoningMode }) =>
      api.scenarioLabLaunch(scenarioId, reasoningMode, token),
    onMutate: ({ scenarioId }) => {
      setLaunchError(null);
      setLaunchingId(scenarioId);
    },
    onSuccess: (run) => {
      setLaunchingId(null);
      void queryClient.invalidateQueries({ queryKey: ["scenario-lab-catalog"] });
      void queryClient.invalidateQueries({ queryKey: ["scenario-lab-runs"] });
      toast.push({
        title: `Launched Scenario ${run.scenario_id}`,
        detail: `Run ${run.id} (${run.reasoning_mode})`,
        tone: "info",
      });
      onOpenRun(run.id);
    },
    onError: (err) => {
      setLaunchingId(null);
      setLaunchError(err instanceof Error ? err.message : "Failed to launch scenario");
    },
  });

  const items = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (catalog.data ?? []).filter((item) => {
      if (category !== "All" && item.category !== category) return false;
      if (
        q &&
        !(
          item.id.toLowerCase().includes(q) ||
          item.title.toLowerCase().includes(q) ||
          item.description.toLowerCase().includes(q) ||
          item.target_service.toLowerCase().includes(q)
        )
      ) {
        return false;
      }
      return true;
    });
  }, [catalog.data, category, search]);

  const rd = readiness.data;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Scenario Lab (A–R)"
        subtitle="Execute official reliability, causal investigation, safety, remediation, and AI guardrail scenarios end-to-end through the real engines with zero hardcoded outcomes."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {!token && <OperatorTokenBar compact />}
            <div className="inline-flex rounded-md border border-border-subtle bg-surface p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setMode("deterministic")}
                className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 transition ${
                  mode === "deterministic"
                    ? "bg-brand-soft font-medium text-brand"
                    : "text-ink-secondary hover:text-ink-primary"
                }`}
              >
                <Terminal className="size-3.5" />
                Deterministic
              </button>
              <button
                type="button"
                onClick={() => setMode("live_ai")}
                className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 transition ${
                  mode === "live_ai"
                    ? "bg-sky-500/15 font-medium text-tone-info"
                    : "text-ink-secondary hover:text-ink-primary"
                }`}
              >
                <Sparkles className="size-3.5" />
                Live AI (Groq)
              </button>
            </div>
          </div>
        }
      />

      {/* Compact Demonstration Readiness Strip */}
      <div className="rounded-lg border border-border-subtle bg-surface px-4 py-3">
        {readiness.isError ? (
          <ErrorState error={readiness.error} onRetry={() => void readiness.refetch()} title="Readiness check failed" />
        ) : !rd ? (
          <SkeletonBlock rows={1} />
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-semibold text-ink-primary">Environment Readiness</span>
              <span className="inline-flex items-center gap-1.5">
                <span className="text-ink-muted">API/DB:</span>
                <StatusPill status={rd.backend_ready ? "ready" : "unavailable"} />
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="text-ink-muted">Worker:</span>
                <StatusPill status={rd.worker.status} />
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="text-ink-muted">Telemetry:</span>
                <StatusPill
                  status={
                    Object.values(rd.telemetry).every((t) => t.status === "ready")
                      ? "ready"
                      : "degraded"
                  }
                />
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="text-ink-muted">Simulator:</span>
                <StatusPill status={rd.simulator_enabled ? "enabled" : "disabled"} />
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="text-ink-muted">AI:</span>
                <StatusPill status={rd.groq.status} />
              </span>
            </div>
            <div className="flex items-center gap-3 font-mono text-[11px] text-ink-secondary">
              <span>
                Fixtures: <strong className="text-ink-primary">{rd.fixtures_valid}/{rd.fixtures_total}</strong>
              </span>
              <span>
                Verified runs: <strong className="text-ink-primary">{rd.verified_scenarios}/18</strong>
              </span>
              <ProvenanceBadge provenance="specification-derived" />
            </div>
          </div>
        )}
      </div>

      {launchError && <ErrorState error={new Error(launchError)} title="Scenario launch failed" />}

      {/* Search + Category Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Scenario categories">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              role="tab"
              aria-selected={category === cat}
              onClick={() => setCategory(cat)}
              className={`rounded-md border px-2.5 py-1 text-xs transition ${
                category === cat
                  ? "border-brand/40 bg-brand-soft font-medium text-brand"
                  : "border-border-subtle bg-surface text-ink-secondary hover:text-ink-primary"
              }`}
            >
              {CATEGORY_DISPLAY[cat] ?? cat}
            </button>
          ))}
        </div>

        <label className="relative flex w-full items-center sm:w-64">
          <Search className="pointer-events-none absolute left-2.5 size-3.5 text-ink-muted" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter scenarios by ID or keyword…"
            className="w-full rounded-md border border-border-subtle bg-surface py-1.5 pl-8 pr-3 text-xs text-ink-primary placeholder:text-ink-muted"
          />
        </label>
      </div>

      {/* Scenario Catalog Grid */}
      {catalog.isPending ? (
        <SkeletonBlock rows={6} />
      ) : catalog.isError ? (
        <ErrorState error={catalog.error} onRetry={() => void catalog.refetch()} title="Failed to load catalog" />
      ) : (
        <div className="grid gap-3.5 md:grid-cols-2 xl:grid-cols-3">
          {items.map((item) => {
            const modeSupported = item.supported_modes.includes(mode);
            const effectiveMode = modeSupported ? mode : item.supported_modes[0] ?? "deterministic";
            const isRunningThis = launchingId === item.id;
            const disabled = !token || !item.fixture_valid || isRunningThis;
            const latest = item.latest_run;
            const displayState =
              latest?.acceptance?.status === "PASS"
                ? "PASSED"
                : latest?.acceptance?.status === "FAIL"
                  ? "FAILED"
                  : item.readiness;

            return (
              <article
                key={item.id}
                className="flex flex-col justify-between rounded-lg border border-border-subtle bg-surface p-4 transition hover:border-border-strong"
              >
                <div className="space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="rounded bg-surface-secondary px-1.5 py-0.5 font-mono text-xs font-bold text-brand">
                          {item.id}
                        </span>
                        {item.flagship && (
                          <span className="rounded border border-brand/30 bg-brand-soft px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase text-brand">
                            Flagship
                          </span>
                        )}
                        <span className="text-[11px] text-ink-muted">{item.category}</span>
                      </div>
                      <h3 className="mt-1 text-sm font-semibold text-ink-primary">{item.title}</h3>
                    </div>
                    <StatusPill status={displayState} />
                  </div>

                  <p className="line-clamp-2 text-xs leading-relaxed text-ink-secondary">
                    {item.description}
                  </p>

                  <div className="rounded-md border border-border-subtle bg-surface-elevated px-3 py-2 text-[11px]">
                    <span className="font-semibold text-ink-primary">Expected outcome: </span>
                    <span className="text-ink-secondary">{item.expected_behavior}</span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                    <ProvenanceBadge provenance={item.provenance} />
                    <span className="rounded border border-border-subtle bg-surface-secondary px-1.5 py-0.5 font-mono text-ink-secondary">
                      {item.target_service}
                    </span>
                    <span className="rounded border border-border-subtle bg-surface-secondary px-1.5 py-0.5 font-mono text-ink-secondary">
                      {item.supported_modes.join(" / ")}
                    </span>
                    {!modeSupported && (
                      <span className="text-tone-warning">uses deterministic</span>
                    )}
                  </div>
                </div>

                <div className="mt-3.5 space-y-2 border-t border-border-subtle pt-3">
                  {latest && (
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <div className="flex items-center gap-1.5">
                        <IdBadge id={latest.id} keep={8} onClick={() => onOpenRun(latest.id)} />
                        {latest.acceptance && (
                          <StatusPill status={latest.acceptance.status} />
                        )}
                      </div>
                      {latest.incident_id && (
                        <button
                          type="button"
                          onClick={() => onOpenIncident(latest.incident_id!)}
                          className="font-mono text-brand hover:underline"
                        >
                          Incident ↗
                        </button>
                      )}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Button
                      size="sm"
                      variant={item.flagship ? "primary" : "secondary"}
                      loading={isRunningThis}
                      disabled={disabled}
                      title={!token ? "Unlock Operator Token in header or above before launching" : undefined}
                      icon={latest ? <RotateCcw className="size-3.5" /> : <Play className="size-3.5" />}
                      onClick={() => launchMutation.mutate({ scenarioId: item.id, reasoningMode: effectiveMode })}
                    >
                      {latest ? "Run Again" : "Run Scenario"}
                    </Button>
                    {latest && (
                      <Button
                        size="sm"
                        variant="ghost"
                        icon={<Eye className="size-3.5" />}
                        onClick={() => onOpenRun(latest.id)}
                      >
                        Inspect Run
                      </Button>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Historical Executions Table */}
      <Panel
        dense
        title="Previous Scenario Executions"
        subtitle="Persisted scenario runs across deterministic and Live AI modes. Click any run ID to inspect stages, evidence, and acceptance checks."
      >
        {runs.isPending ? (
          <SkeletonBlock rows={3} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border-subtle text-[11px] uppercase text-ink-muted">
                  <th className="py-2 pr-3">Scenario</th>
                  <th className="py-2 pr-3">Run ID</th>
                  <th className="py-2 pr-3">Mode</th>
                  <th className="py-2 pr-3">Provenance</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Incident</th>
                  <th className="py-2 pr-3">Started</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {(runs.data ?? []).slice(0, 15).map((r) => (
                  <tr key={r.id} className="hover:bg-surface-elevated">
                    <td className="py-2 pr-3 font-mono font-bold text-ink-primary">{r.scenario_id}</td>
                    <td className="py-2 pr-3">
                      <IdBadge id={r.id} keep={10} onClick={() => onOpenRun(r.id)} />
                    </td>
                    <td className="py-2 pr-3 font-mono text-ink-secondary">{r.reasoning_mode}</td>
                    <td className="py-2 pr-3">
                      <ProvenanceBadge provenance={r.provenance} />
                    </td>
                    <td className="py-2 pr-3">
                      <StatusPill status={r.status} />
                    </td>
                    <td className="py-2 pr-3">
                      {r.incident_id ? (
                        <IdBadge id={r.incident_id} keep={10} onClick={() => onOpenIncident(r.incident_id!)} />
                      ) : (
                        <span className="text-ink-muted">None</span>
                      )}
                    </td>
                    <td className="py-2 pr-3 text-ink-secondary">{formatBstShort(r.created_at)}</td>
                    <td className="py-2 text-right">
                      <Button size="sm" variant="ghost" onClick={() => onOpenRun(r.id)}>
                        Inspect
                      </Button>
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
