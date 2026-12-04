import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { StatusPill } from "../components/ui/StatusPill";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import type { Autonomy } from "../types/agent";

const bst = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

export function Settings() {
  const { token } = useOperatorAuth();
  const queryClient = useQueryClient();

  const agentStatus = useQuery({
    queryKey: ["agent-status"],
    queryFn: api.agentStatus,
    refetchInterval: 5000,
  });
  const slo = useQuery({ queryKey: ["slo"], queryFn: api.slo });
  const learningSummary = useQuery({
    queryKey: ["learning-summary"],
    queryFn: api.learningSummary,
    refetchInterval: 8000,
  });
  const corrections = useQuery({
    queryKey: ["learning-corrections"],
    queryFn: api.learningCorrections,
    refetchInterval: 8000,
  });

  const updateControls = useMutation({
    mutationFn: ({
      path,
      autonomy,
    }: {
      path: "autonomy" | "kill-switch/activate" | "kill-switch/deactivate";
      autonomy?: Autonomy;
    }) =>
      api.agentControls(
        path,
        {
          version: agentStatus.data!.controls.version,
          ...(autonomy ? { autonomy } : {}),
        },
        token,
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["agent-status"] });
      void queryClient.invalidateQueries({ queryKey: ["scenario-lab-readiness"] });
    },
  });

  const controls = agentStatus.data?.controls;
  const provider = agentStatus.data?.providers;
  const ls = learningSummary.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Settings &amp; Learn History</h1>
        <p className="text-sm text-slate-400">
          Operator credentials, autonomy controls, reasoning provider status, and R14 learning
          correction records.
        </p>
      </div>

      <Panel title="Operator Session & Autonomy Controls">
        <div className="space-y-4">
          <OperatorTokenBar />
          {controls && (
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <label className="text-slate-400">
                Autonomy level:
                <select
                  aria-label="Global autonomy"
                  disabled={!token || updateControls.isPending}
                  value={controls.autonomy}
                  onChange={(e) =>
                    updateControls.mutate({
                      path: "autonomy",
                      autonomy: e.target.value as Autonomy,
                    })
                  }
                  className="ml-2 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-200"
                >
                  <option value="L0">L0 · Observe</option>
                  <option value="L1">L1 · Suggest</option>
                  <option value="L2">L2 · Act with approval</option>
                  <option value="L3">L3 · Act within guardrails</option>
                </select>
              </label>
              <button
                type="button"
                disabled={!token || updateControls.isPending}
                onClick={() =>
                  updateControls.mutate({
                    path: controls.stopped ? "kill-switch/deactivate" : "kill-switch/activate",
                  })
                }
                className="rounded border border-red-500/50 bg-red-950/60 px-3 py-1.5 text-red-200 disabled:opacity-40"
              >
                {controls.stopped ? "Deactivate Emergency Stop" : "Activate Emergency Stop"}
              </button>
              <span className="text-slate-400">
                Effective: <strong className="text-white">{controls.effective_autonomy}</strong>
              </span>
            </div>
          )}
          {updateControls.isError && (
            <p role="alert" className="text-xs text-red-300">
              {updateControls.error.message}
            </p>
          )}
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Reasoning Provider & Rate Limits">
          {provider ? (
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-xs">
              <dt className="text-slate-400">Primary provider</dt>
              <dd className="font-mono text-white">
                {provider.primary.provider} ({provider.primary.model ?? "none"}) ·{" "}
                <StatusPill status={provider.primary.status} />
              </dd>
              <dt className="text-slate-400">Fallback</dt>
              <dd className="font-mono text-slate-200">
                {provider.fallback?.provider ?? "disabled"} ({provider.fallback?.status ?? "—"})
              </dd>
              {provider.rate_limit && (
                <>
                  <dt className="text-slate-400">Rate limits</dt>
                  <dd className="font-mono text-slate-300">
                    RPM {provider.rate_limit.rpm.used}/{provider.rate_limit.rpm.limit} · TPM{" "}
                    {provider.rate_limit.tpm.used}/{provider.rate_limit.tpm.limit} · RPD{" "}
                    {provider.rate_limit.rpd.used}/{provider.rate_limit.rpd.limit}
                  </dd>
                </>
              )}
            </dl>
          ) : (
            <p className="text-xs text-slate-400">Loading provider status…</p>
          )}
        </Panel>

        <Panel title="SLO Policy Defaults">
          {slo.data ? (
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-xs">
              <dt className="text-slate-400">Objective</dt>
              <dd className="font-mono text-white">{(slo.data.target * 100).toFixed(2)}%</dd>
              <dt className="text-slate-400">Budget window</dt>
              <dd className="font-mono text-white">{slo.data.error_budget_window_days} days</dd>
              <dt className="text-slate-400">Exclusions</dt>
              <dd className="font-mono text-slate-300">{slo.data.exclusions.join(", ")}</dd>
            </dl>
          ) : (
            <p className="text-xs text-slate-400">Loading SLO configuration…</p>
          )}
        </Panel>
      </div>

      {/* Learn Stage Summary & Correction History */}
      <Panel title="Learn Stage — Attribution Calibration & Correction History (R14)">
        {ls && (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <Stat label="Investigations" value={String(ls.total_investigations)} />
              <Stat label="Reviewed" value={String(ls.reviewed_count)} />
              <Stat label="Confirmed" value={String(ls.confirmed_count)} />
              <Stat label="Corrected" value={String(ls.corrected_count)} />
              <Stat label="Abstained" value={String(ls.abstained_count)} />
              <Stat
                label="Evidence Complete"
                value={
                  ls.evidence_path_completeness_rate == null
                    ? "—"
                    : `${(ls.evidence_path_completeness_rate * 100).toFixed(1)}%`
                }
              />
            </div>
            <p className="text-xs text-slate-400">
              {ls.note} (Advisories retrieved across investigations: {ls.advisories_retrieved_count})
            </p>
          </div>
        )}
        <div className="mt-4">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
            Persisted Operator Corrections ({corrections.data?.length ?? 0})
          </h3>
          {!corrections.data?.length ? (
            <p className="text-xs text-slate-500">
              No human attribution corrections recorded yet.
            </p>
          ) : (
            <div className="space-y-2">
              {corrections.data.slice(0, 15).map((item) => (
                <div
                  key={item.id}
                  className="rounded border border-slate-800 bg-slate-950/60 p-2.5 text-xs"
                >
                  <div className="flex flex-wrap justify-between gap-2">
                    <span className="font-medium text-white">
                      {item.service} · {item.mechanism}
                    </span>
                    <span className="font-mono text-slate-400">{bst(item.corrected_at)}</span>
                  </div>
                  <p className="mt-1 text-slate-300">
                    {item.actor}: {item.rationale}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </Panel>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
      <div className="text-[11px] uppercase text-slate-500">{label}</div>
      <div className="mt-1 font-mono text-lg font-semibold text-white">{value}</div>
    </div>
  );
}
