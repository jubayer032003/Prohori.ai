import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBst, formatHumanLabel, formatPct } from "../lib/format";

export function RecoveryVerification({ onOpenIncident }: { onOpenIncident: (incidentId: string) => void }) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const [selectedSagaId, setSelectedSagaId] = useState("");
  const [rationale, setRationale] = useState("Verified independent cause removal and 300s recovery hold.");

  const sagas = useQuery({
    queryKey: ["remediation-sagas"],
    queryFn: api.remediationSagas,
    refetchInterval: 4500,
  });

  const verifiedSagas = (sagas.data ?? []).filter((s) => Boolean(s.verification) || s.status === "waiting_for_verification");
  const activeSaga = verifiedSagas.find((s) => s.id === selectedSagaId) ?? verifiedSagas[0];

  const incDetail = useQuery({
    queryKey: ["verify-incident", activeSaga?.authorization.incident_id],
    queryFn: () => api.incident(activeSaga!.authorization.incident_id),
    enabled: Boolean(activeSaga?.authorization.incident_id),
  });
  const baseEval = useQuery({
    queryKey: ["verify-base-eval", incDetail.data?.evaluation_id],
    queryFn: () => api.evaluation(incDetail.data!.evaluation_id!),
    enabled: Boolean(incDetail.data?.evaluation_id),
  });

  const closeIncident = useMutation({
    mutationFn: () =>
      api.remediationReview(
        activeSaga!.id,
        { version: activeSaga!.version, action: "close", rationale },
        token,
      ),
    onSuccess: () => {
      toast.push({ title: "Incident closed after verified recovery", tone: "success" });
      void sagas.refetch();
      void incDetail.refetch();
    },
  });

  const v = activeSaga?.verification;
  const holdRequired = v?.hold_seconds ?? 300;
  const holdCovered = v?.window?.coverage_seconds ?? 0;
  const holdPct = Math.min(100, Math.round((holdCovered / Math.max(1, holdRequired)) * 100));

  const comparisonChart =
    baseEval.data && v?.window
      ? [
          {
            window: "Before Remediation",
            availabilityPct: baseEval.data.window.sli ? Number(baseEval.data.window.sli) * 100 : 0,
          },
          {
            window: "Post-Sync Recovery",
            availabilityPct: v.window.sli ? Number(v.window.sli) * 100 : 0,
          },
        ]
      : [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Recovery Verification"
        subtitle="Separately proves whether the technical cause was removed and whether user-visible symptoms actually recovered over the required 300-second hold."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {!token && <OperatorTokenBar compact />}
            <select
              aria-label="Select verified Saga"
              value={activeSaga?.id ?? ""}
              onChange={(e) => setSelectedSagaId(e.target.value)}
              className="rounded-md border border-border-subtle bg-surface px-2.5 py-1.5 text-xs text-ink-primary"
            >
              {verifiedSagas.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.authorization.target.namespace}/{s.authorization.target.name} · {s.verification?.status ?? s.status}
                </option>
              ))}
            </select>
          </div>
        }
      />

      {sagas.isPending ? (
        <SkeletonBlock rows={5} />
      ) : !activeSaga || !v ? (
        <Panel dense title="Verification Status">
          <EmptyState
            title="No recovery verifications recorded yet"
            description="Run Scenario A (successful recovery) or Scenario H / M (failed recovery / sustaining storm) in Scenario Lab."
          />
        </Panel>
      ) : (
        <div className="space-y-5">
          {/* Two Mandatory Independent Questions */}
          <div className="grid gap-4 md:grid-cols-2">
            <Panel dense title="1. Was the cause removed?">
              <div className="space-y-2 text-xs">
                <StatusPill
                  status={v.cause_removed ? "cause_removed" : "cause_not_removed"}
                  tone={v.cause_removed ? "success" : "danger"}
                />
                <p className="text-ink-secondary">
                  Applied revision:{" "}
                  <span className="font-mono text-ink-primary">{activeSaga.applied_revision ?? "None"}</span>
                </p>
                <p className="text-ink-secondary">
                  Target:{" "}
                  <span className="font-mono text-ink-primary">
                    {activeSaga.authorization.target.kind}/{activeSaga.authorization.target.namespace}/{activeSaga.authorization.target.name}
                  </span>
                </p>
              </div>
            </Panel>

            <Panel dense title="2. Did user-visible symptoms recover?">
              <div className="space-y-2 text-xs">
                <StatusPill
                  status={
                    v.symptoms_resolved === true
                      ? "symptoms_recovered"
                      : v.symptoms_resolved === false
                        ? v.status
                        : "verification_pending"
                  }
                  tone={
                    v.symptoms_resolved === true
                      ? "success"
                      : v.symptoms_resolved === false
                        ? "danger"
                        : "neutral"
                  }
                />
                {v.sustaining_mechanism && (
                  <p className="text-tone-danger">
                    Sustaining mechanism detected: <strong className="font-mono">{formatHumanLabel(v.sustaining_mechanism)}</strong>
                  </p>
                )}
                {v.window && (
                  <p className="font-mono text-ink-secondary">
                    Eligible: {v.window.eligible} · Failed: {v.window.failed} · Observed SLI:{" "}
                    <strong className="text-ink-primary">{formatPct(v.window.sli)}</strong>
                  </p>
                )}
              </div>
            </Panel>
          </div>

          {/* 300s Hold & Before/After Chart */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel dense title="Recovery Hold & Closure Eligibility">
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-ink-secondary">Verification Status:</span>
                  <StatusPill status={v.status} />
                </div>
                <div>
                  <div className="mb-1 flex justify-between font-mono text-[11px] text-ink-secondary">
                    <span>Hold Window Coverage</span>
                    <span>
                      {holdCovered}s / {holdRequired}s ({holdPct}%)
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-surface-secondary">
                    <div
                      className={`h-full ${v.symptoms_resolved ? "bg-tone-success" : "bg-tone-warning"}`}
                      style={{ width: `${holdPct}%` }}
                    />
                  </div>
                </div>
                {v.window && (
                  <p className="text-[11px] text-ink-muted">
                    Window: {formatBst(v.window.start)} → {formatBst(v.window.end)}
                  </p>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border-subtle pt-3">
                  <IdBadge
                    id={activeSaga.authorization.incident_id}
                    keep={10}
                    onClick={() => onOpenIncident(activeSaga.authorization.incident_id)}
                  />
                  {incDetail.data?.status && <StatusPill status={incDetail.data.status} />}
                </div>

                {activeSaga.status === "verified" && (
                  <div className="space-y-2 border-t border-border-subtle pt-3">
                    <input
                      type="text"
                      value={rationale}
                      onChange={(e) => setRationale(e.target.value)}
                      className="w-full rounded border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
                    />
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!token || rationale.trim().length < 8 || closeIncident.isPending}
                      loading={closeIncident.isPending}
                      onClick={() => closeIncident.mutate()}
                    >
                      Close Verified Incident
                    </Button>
                    {closeIncident.isError && <ErrorState error={closeIncident.error} title="Closure refused" />}
                  </div>
                )}
              </div>
            </Panel>

            <Panel
              dense
              title="Before vs. After Availability"
              subtitle="Comparison uses only persisted detection and post-sync verification windows."
            >
              {comparisonChart.length === 0 ? (
                <EmptyState title="Baseline comparison unavailable" description="Waiting for both baseline and post-sync evaluation windows." />
              ) : (
                <div className="h-48 w-full" aria-label="Before and after availability chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={comparisonChart}>
                      <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
                      <XAxis dataKey="window" tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
                      <YAxis domain={[70, 100]} tickFormatter={(val) => `${val}%`} tick={{ fontSize: 10, fill: "var(--text-muted)" }} width={42} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "var(--bg-surface)",
                          borderColor: "var(--border-subtle)",
                          fontSize: "11px",
                        }}
                      />
                      <Bar dataKey="availabilityPct" fill="var(--success)" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Panel>
          </div>
        </div>
      )}
    </div>
  );
}
