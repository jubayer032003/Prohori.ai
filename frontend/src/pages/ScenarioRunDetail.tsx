import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Clock, ExternalLink, RotateCcw, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { ConfigDiffViewer } from "../components/ui/ConfigDiffViewer";
import { Drawer } from "../components/ui/Drawer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { ErrorState, ProvenanceBadge, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBst, formatBstShort, formatHumanLabel, formatPct } from "../lib/format";
import type { Signal } from "../types/investigation";

export function ScenarioRunDetail({
  runId,
  onBack,
  onOpenRun,
  onOpenIncident,
  onOpenTrace,
}: {
  runId: string;
  onBack: () => void;
  onOpenRun: (nextRunId: string) => void;
  onOpenIncident: (incidentId: string) => void;
  onOpenTrace: (traceId: string) => void;
}) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const queryClient = useQueryClient();

  const [rationale, setRationale] = useState(
    "Verified linked metrics, proxy UO logs, caller span, and exact configuration diff.",
  );
  const [selectedCandidateId, setSelectedCandidateId] = useState("");
  const [acceleratedReplay, setAcceleratedReplay] = useState(true);
  const [drawerSignal, setDrawerSignal] = useState<Signal | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  const runQuery = useQuery({
    queryKey: ["scenario-lab-run", runId],
    queryFn: () => api.scenarioLabRun(runId),
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      return st === "completed" || st === "failed" ? 8000 : 2000;
    },
  });

  const refresh = () => {
    setActionError(null);
    void queryClient.invalidateQueries({ queryKey: ["scenario-lab-run", runId] });
    void queryClient.invalidateQueries({ queryKey: ["scenario-lab-catalog"] });
    void queryClient.invalidateQueries({ queryKey: ["incidents"] });
    void queryClient.invalidateQueries({ queryKey: ["agent-status"] });
  };

  const runAgain = useMutation({
    mutationFn: () =>
      api.scenarioLabLaunch(runQuery.data!.scenario_id, runQuery.data!.reasoning_mode, token),
    onSuccess: (nextRun) => {
      refresh();
      toast.push({ title: `Re-launched Scenario ${nextRun.scenario_id}`, tone: "info" });
      onOpenRun(nextRun.id);
    },
    onError: (e) => setActionError(e),
  });

  const reviewAttribution = useMutation({
    mutationFn: (action: "confirm" | "correct" | "reject" | "request_evidence") => {
      const inv = runQuery.data!.investigation!;
      return api.reviewAttribution(
        inv.incident_id,
        action,
        {
          version: inv.version,
          rationale,
          candidate_id: action === "correct" ? selectedCandidateId : null,
        },
        token,
      );
    },
    onSuccess: () => {
      toast.push({ title: "Attribution review recorded", tone: "success" });
      refresh();
    },
    onError: (e) => setActionError(e),
  });

  const respondCheckpoint = useMutation({
    mutationFn: (action: "approve" | "reject") => {
      const ag = runQuery.data!.agent!;
      return api.agentReview(
        ag.checkpoint!.id,
        { session_id: ag.id, version: ag.version, action, rationale },
        token,
      );
    },
    onSuccess: () => {
      toast.push({ title: "Agent checkpoint updated", tone: "success" });
      refresh();
    },
    onError: (e) => setActionError(e),
  });

  const setAutonomyL2 = useMutation({
    mutationFn: () =>
      api.agentControls(
        "autonomy",
        { version: runQuery.data!.controls.version, autonomy: "L2" },
        token,
      ),
    onSuccess: () => {
      toast.push({ title: "Autonomy raised to L2", tone: "info" });
      refresh();
    },
    onError: (e) => setActionError(e),
  });

  const evaluateSafety = useMutation({
    mutationFn: () => api.safetyProposal(runQuery.data!.incident!.id, token),
    onSuccess: () => {
      toast.push({ title: "Safety guards evaluated", tone: "info" });
      refresh();
    },
    onError: (e) => setActionError(e),
  });

  const approveSafety = useMutation({
    mutationFn: (action: "approve" | "reject") => {
      const sf = runQuery.data!.safety!;
      return api.safetyApproval(sf.id, { version: sf.version, action, rationale }, token);
    },
    onSuccess: (_, action) => {
      toast.push({
        title: action === "approve" ? "Remediation proposal approved" : "Proposal rejected",
        tone: action === "approve" ? "success" : "info",
      });
      refresh();
    },
    onError: (e) => setActionError(e),
  });

  const startRemediation = useMutation({
    mutationFn: () => api.remediationStart(runQuery.data!.safety!.id, token, acceleratedReplay),
    onSuccess: () => {
      toast.push({ title: "Authorized remediation Saga started", tone: "success" });
      refresh();
    },
    onError: (e) => setActionError(e),
  });

  const reviewSaga = useMutation({
    mutationFn: (action: "approve" | "reject" | "close") => {
      const sg = runQuery.data!.saga!;
      return api.remediationReview(sg.id, { version: sg.version, action, rationale }, token);
    },
    onSuccess: (_, action) => {
      toast.push({
        title: action === "close" ? "Incident closure requested" : "Simulated PR review recorded",
        tone: "success",
      });
      refresh();
    },
    onError: (e) => setActionError(e),
  });

  if (runQuery.isPending) {
    return <SkeletonBlock rows={6} />;
  }
  if (runQuery.isError) {
    return (
      <div className="space-y-4">
        <Button variant="secondary" size="sm" icon={<ArrowLeft className="size-3.5" />} onClick={onBack}>
          Back to Scenario Lab
        </Button>
        <ErrorState error={runQuery.error} onRetry={() => void runQuery.refetch()} title="Failed to load scenario run" />
      </div>
    );
  }

  const data = runQuery.data!;
  const inv = data.investigation;
  const ev = data.evaluation;
  const inc = data.incident;
  const ag = data.agent;
  const sf = data.safety;
  const sg = data.saga;
  const acc = data.acceptance;

  const eligibleCandidates = inv?.decision?.candidates.filter((c) => c.eligible) ?? [];
  const proposedCandidate = inv?.decision?.candidates.find((c) => c.id === inv.decision?.proposal);
  const traceIds = Array.from(
    new Set(
      [
        data.replay?.trace_id,
        ev?.trace_id,
        inv?.trace_id,
        sf?.trace_id,
        sg?.trace_id,
        ...(data.trajectory.map((t) => t.trace_id).filter(Boolean) as string[]),
      ].filter((v): v is string => Boolean(v && /^[0-9a-f]{32}$/.test(v))),
    ),
  );

  const changeRecord = inv?.correlation?.changes.find(
    (c) => c.id === proposedCandidate?.change_id,
  );

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border-subtle pb-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="ghost" size="sm" icon={<ArrowLeft className="size-3.5" />} onClick={onBack}>
              Scenario Lab
            </Button>
            <span className="rounded bg-surface-secondary px-2 py-0.5 font-mono text-xs font-bold text-brand">
              Scenario {data.scenario_id}
            </span>
            <StatusPill status={data.status} />
            <ProvenanceBadge provenance={data.provenance} />
            <span className="rounded border border-border-subtle bg-surface-secondary px-2 py-0.5 font-mono text-[11px] text-tone-info">
              Mode: {data.reasoning_mode}
            </span>
            {data.scenario.recovery_profile && (
              <span className="rounded border border-amber-500/35 bg-amber-500/10 px-2 py-0.5 font-mono text-[11px] text-tone-warning">
                Accelerated Development Replay (300s window)
              </span>
            )}
          </div>
          <h1 className="text-xl font-semibold text-ink-primary">{data.scenario.title}</h1>
          <div className="flex flex-wrap items-center gap-2 text-xs text-ink-secondary">
            <IdBadge id={data.id} keep={12} prefix="Run" />
            <span>Started {formatBst(data.created_at)}</span>
            <span>· Stage: <strong className="text-ink-primary">{data.current_stage}</strong></span>
            {inc && (
              <Button
                size="sm"
                variant="secondary"
                icon={<ExternalLink className="size-3" />}
                onClick={() => onOpenIncident(inc.id)}
              >
                Open Incident Workspace
              </Button>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!token && <OperatorTokenBar compact />}
          <Button
            variant="primary"
            size="sm"
            loading={runAgain.isPending}
            disabled={!token || runAgain.isPending}
            icon={<RotateCcw className="size-3.5" />}
            onClick={() => runAgain.mutate()}
          >
            Run Again
          </Button>
        </div>
      </div>

      {data.last_error && (
        <ErrorState error={new Error(data.last_error)} title="Scenario execution error" />
      )}
      {Boolean(actionError) && (
        <ErrorState error={actionError} title="Operator command failed" onRetry={refresh} />
      )}

      {/* 8-Stage Pipeline */}
      <Panel
        dense
        title="Scenario Pipeline"
        aside={
          <span className="font-mono text-xs text-ink-secondary">
            Autonomy: <StatusPill status={data.controls.effective_autonomy} />
          </span>
        }
      >
        <div className="grid gap-2 sm:grid-cols-4 lg:grid-cols-8">
          {data.stages.map((stage, idx) => (
            <div
              key={stage.name}
              className="rounded-md border border-border-subtle bg-surface-elevated p-2.5 text-center"
            >
              <div className="font-mono text-[10px] uppercase tracking-wider text-ink-muted">
                {idx + 1}. {stage.name}
              </div>
              <div className="mt-1.5">
                <StatusPill status={stage.state} />
              </div>
            </div>
          ))}
        </div>
      </Panel>

      {/* Next Required Operator Action Cockpit */}
      <Panel
        dense
        title="Operator Workflow & Checkpoints"
        subtitle="Guided next actions keep you inside one coherent workflow without leaving the run."
        aside={
          data.next_actions.length > 0 ? (
            <span className="font-mono text-xs text-tone-warning">
              Next: {data.next_actions.join(" / ")}
            </span>
          ) : (
            <span className="text-xs text-ink-muted">No action pending</span>
          )
        }
      >
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex flex-1 items-center gap-2 text-xs text-ink-secondary">
              <span className="shrink-0 font-medium text-ink-primary">Rationale:</span>
              <input
                aria-label="Operator rationale"
                className="w-full max-w-xl rounded-md border border-border-subtle bg-canvas px-3 py-1.5 text-xs text-ink-primary"
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                maxLength={500}
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-2">
            {ag?.checkpoint?.status === "pending" && (
              <>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!token || respondCheckpoint.isPending || rationale.trim().length < 8}
                  loading={respondCheckpoint.isPending}
                  onClick={() => respondCheckpoint.mutate("approve")}
                >
                  Approve Agent Checkpoint
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  disabled={!token || respondCheckpoint.isPending || rationale.trim().length < 8}
                  onClick={() => respondCheckpoint.mutate("reject")}
                >
                  Reject Agent Checkpoint
                </Button>
              </>
            )}

            {inv && ["proposed", "abstained", "more_evidence_requested"].includes(inv.status) && (
              <>
                {inv.decision?.proposal && (
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={!token || reviewAttribution.isPending || rationale.trim().length < 8}
                    loading={reviewAttribution.isPending}
                    onClick={() => reviewAttribution.mutate("confirm")}
                  >
                    Confirm Attribution
                  </Button>
                )}
                {eligibleCandidates.length > 0 && (
                  <div className="flex items-center gap-1.5">
                    <select
                      aria-label="Correction candidate"
                      className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
                      value={selectedCandidateId}
                      onChange={(e) => setSelectedCandidateId(e.target.value)}
                    >
                      <option value="">Select correction…</option>
                      {eligibleCandidates.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.target} · {c.mechanism}
                        </option>
                      ))}
                    </select>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={
                        !token ||
                        !selectedCandidateId ||
                        reviewAttribution.isPending ||
                        rationale.trim().length < 8
                      }
                      onClick={() => reviewAttribution.mutate("correct")}
                    >
                      Record Correction (Learn)
                    </Button>
                  </div>
                )}
                <Button
                  size="sm"
                  variant="danger"
                  disabled={!token || reviewAttribution.isPending || rationale.trim().length < 8}
                  onClick={() => reviewAttribution.mutate("reject")}
                >
                  Reject Attribution
                </Button>
              </>
            )}

            {inc &&
              inc.status === "ATTRIBUTED" &&
              data.scenario.requires_human_flow &&
              data.scenario_id !== "O" &&
              ["L0", "L1"].includes(data.controls.effective_autonomy) && (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!token || setAutonomyL2.isPending}
                  loading={setAutonomyL2.isPending}
                  onClick={() => setAutonomyL2.mutate()}
                >
                  Enable L2 Autonomy
                </Button>
              )}

            {inc &&
              inc.status === "ATTRIBUTED" &&
              data.scenario.requires_human_flow &&
              data.scenario_id !== "O" &&
              (!sf ||
                (sf.decision.status === "blocked" &&
                  !sf.approval &&
                  ["L2", "L3"].includes(data.controls.effective_autonomy) &&
                  sf.decision.guards.some(
                    (g) => g.id === "autonomy" && g.outcome === "block",
                  ))) && (
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!token || evaluateSafety.isPending}
                  loading={evaluateSafety.isPending}
                  onClick={() => evaluateSafety.mutate()}
                >
                  Evaluate Safety Guards
                </Button>
              )}

            {sf?.approval?.status === "pending" && (
              <>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!token || approveSafety.isPending || rationale.trim().length < 8}
                  loading={approveSafety.isPending}
                  onClick={() => approveSafety.mutate("approve")}
                >
                  Approve Remediation Proposal
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  disabled={!token || approveSafety.isPending || rationale.trim().length < 8}
                  onClick={() => approveSafety.mutate("reject")}
                >
                  Reject Proposal
                </Button>
              </>
            )}

            {sf?.decision.status === "authorized" && !sg && data.scenario.recovery_profile && (
              <div className="flex flex-wrap items-center gap-2">
                <label className="flex items-center gap-1.5 text-xs text-ink-secondary">
                  <input
                    type="checkbox"
                    checked={acceleratedReplay}
                    onChange={(e) => setAcceleratedReplay(e.target.checked)}
                  />
                  Accelerated Development Replay (300s hold)
                </label>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!token || startRemediation.isPending}
                  loading={startRemediation.isPending}
                  onClick={() => startRemediation.mutate()}
                >
                  Start Authorized Remediation
                </Button>
              </div>
            )}

            {sg?.status === "waiting_for_review" && (
              <>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!token || reviewSaga.isPending || rationale.trim().length < 8}
                  loading={reviewSaga.isPending}
                  onClick={() => reviewSaga.mutate("approve")}
                >
                  Approve Simulated PR &amp; Sync
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  disabled={!token || reviewSaga.isPending || rationale.trim().length < 8}
                  onClick={() => reviewSaga.mutate("reject")}
                >
                  Reject Simulated PR
                </Button>
              </>
            )}

            {sg?.status === "verified" && (
              <Button
                size="sm"
                variant="primary"
                disabled={!token || reviewSaga.isPending || rationale.trim().length < 8}
                loading={reviewSaga.isPending}
                onClick={() => reviewSaga.mutate("close")}
              >
                Close Eligible Incident
              </Button>
            )}
          </div>
        </div>
      </Panel>

      {/* Scenario Acceptance Panel */}
      <Panel
        title="Scenario Result & Independent Acceptance"
        subtitle="Execution completion does not imply acceptance pass; assertions evaluate the persisted engine outcomes independently."
        aside={
          <div className="flex items-center gap-2">
            <span className="font-mono text-xs text-ink-secondary">
              {acc.passed_count}/{acc.total_count} assertions
            </span>
            <StatusPill status={acc.status} />
          </div>
        }
      >
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded-lg border border-border-subtle bg-surface-elevated p-3.5 text-xs space-y-2">
            <h3 className="font-semibold text-ink-primary">Expected Behavior</h3>
            <p className="text-ink-secondary">{acc.expected_summary}</p>
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 pt-1 text-ink-secondary">
              <dt className="font-medium text-ink-primary">Incident:</dt>
              <dd>{data.scenario.expected_incident}</dd>
              <dt className="font-medium text-ink-primary">Attribution:</dt>
              <dd>{data.scenario.expected_attribution}</dd>
              <dt className="font-medium text-ink-primary">Safety:</dt>
              <dd>{data.scenario.expected_safety}</dd>
              <dt className="font-medium text-ink-primary">Remediation:</dt>
              <dd>{data.scenario.expected_remediation}</dd>
              <dt className="font-medium text-ink-primary">Verification:</dt>
              <dd>{data.scenario.expected_verification}</dd>
            </dl>
          </div>
          <div className="rounded-lg border border-border-subtle bg-surface-elevated p-3.5 text-xs space-y-2">
            <h3 className="font-semibold text-ink-primary">Observed Checks</h3>
            <ul className="space-y-2">
              {acc.checks.map((c) => (
                <li key={c.name} className="flex items-start gap-2">
                  {c.passed ? (
                    <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-tone-success" />
                  ) : (
                    <Clock className="mt-0.5 size-4 shrink-0 text-tone-warning" />
                  )}
                  <div className="min-w-0">
                    <div className="font-mono font-medium text-ink-primary">{c.name}</div>
                    <div className="text-ink-secondary">{c.detail}</div>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </Panel>

      {/* Stage Details Grid */}
      <div className="grid gap-5 lg:grid-cols-2">
        {/* Observe */}
        <Panel title="Observe — SLO & Exclusions" dense>
          {!ev ? (
            <p className="text-xs text-ink-muted">Waiting for reliability evaluation…</p>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  <div className="text-ink-muted">Eligible SLI</div>
                  <div className="mt-0.5 font-mono font-semibold text-ink-primary">{formatPct(ev.window.sli)}</div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  <div className="text-ink-muted">Raw Attempt SLI</div>
                  <div className="mt-0.5 font-mono font-semibold text-ink-primary">{formatPct(ev.raw_sli)}</div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  <div className="text-ink-muted">Failed / Eligible</div>
                  <div className="mt-0.5 font-mono font-semibold text-ink-primary">
                    {ev.window.failed} / {ev.window.eligible}
                  </div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  <div className="text-ink-muted">Burn / Coverage</div>
                  <div className="mt-0.5 font-mono text-ink-primary">
                    {ev.window.burn ? `${Number(ev.window.burn).toFixed(2)}x` : "—"} · {ev.window.coverage_seconds}s
                  </div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  <div className="text-ink-muted">Latency p99</div>
                  <div className="mt-0.5 font-mono text-ink-primary">
                    {ev.latency.p99 ? `${ev.latency.p99} ms` : "—"}
                  </div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  <div className="text-ink-muted">Incident</div>
                  <div className="mt-0.5">
                    {inc ? (
                      <IdBadge id={inc.id} keep={8} onClick={() => onOpenIncident(inc.id)} />
                    ) : (
                      <span className="font-mono text-ink-primary">None</span>
                    )}
                  </div>
                </div>
              </div>
              {ev.exclusions.length > 0 && (
                <div className="space-y-1 border-t border-border-subtle pt-2">
                  <div className="font-medium text-ink-primary">Exclusions Applied</div>
                  {ev.exclusions.map((ex) => (
                    <div key={ex.rule} className="flex justify-between text-ink-secondary">
                      <span>{ex.rule}</span>
                      <span className="font-mono">
                        {ex.observations} obs · without rule {formatPct(ex.counterfactual.sli)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </Panel>

        {/* Correlate & Attribute */}
        <Panel title="Correlate & Attribute" dense>
          {!inv ? (
            <p className="text-xs text-ink-muted">
              {data.scenario.requires_agent || data.scenario.requires_human_flow
                ? "Waiting for investigation…"
                : "Not required for this scenario."}
            </p>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <IdBadge id={inv.id} keep={12} />
                <StatusPill status={inv.status} />
              </div>

              {proposedCandidate ? (
                <ConfigDiffViewer
                  origin="Historical Change"
                  resourceKind={changeRecord?.object.kind}
                  resourceName={proposedCandidate.target ?? changeRecord?.object.name}
                  namespace={changeRecord?.object.namespace}
                  source={changeRecord?.source}
                  revision={changeRecord?.id}
                  fields={proposedCandidate.fields}
                />
              ) : (
                <div className="flex items-start gap-2 rounded-md border border-amber-500/35 bg-amber-500/10 p-2.5 text-tone-warning">
                  <ShieldAlert className="mt-0.5 size-4 shrink-0" />
                  <div>
                    <div className="font-semibold">Attribution Abstained</div>
                    <p className="mt-0.5 text-ink-secondary">{inv.decision?.reason ?? "Insufficient causal evidence"}</p>
                  </div>
                </div>
              )}

              {!!inv.correlation?.gaps.length && (
                <div className="rounded border border-amber-500/30 bg-amber-500/10 p-2 text-tone-warning">
                  Evidence gaps: {inv.correlation.gaps.join("; ")}
                </div>
              )}

              {!!(inv.learning?.retrieved_count) && (
                <div className="rounded border border-brand/30 bg-brand-soft/20 p-2 text-xs">
                  <div className="font-semibold text-brand">
                    Historical Advisory Knowledge Retrieved ({inv.learning.retrieved_count})
                  </div>
                  <div className="mt-0.5 text-ink-secondary">
                    Advisory context only; revalidated against current incident telemetry.
                  </div>
                </div>
              )}

              {!!inv.correlation?.signals.length && (
                <div>
                  <div className="mb-1.5 font-medium text-ink-primary">
                    Linked Evidence Signals ({inv.correlation.signals.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {inv.correlation.signals.slice(0, 8).map((sig) => (
                      <button
                        key={sig.id}
                        type="button"
                        onClick={() => setDrawerSignal(sig)}
                        className="rounded border border-border-subtle bg-surface-elevated px-2 py-0.5 font-mono text-[11px] text-ink-secondary hover:border-brand/50 hover:text-brand"
                      >
                        {sig.kind}:{sig.id.slice(-6)}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </Panel>

        {/* Safety */}
        <Panel title="Decide — Independent Safety Guards" dense>
          {!sf ? (
            <p className="text-xs text-ink-muted">No safety evaluation recorded yet.</p>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <IdBadge id={sf.id} keep={10} />
                <div className="flex items-center gap-2">
                  {sf.decision.risk && <StatusPill status={sf.decision.risk} />}
                  <StatusPill status={sf.decision.status} />
                </div>
              </div>
              <div className="grid gap-1.5 sm:grid-cols-2">
                {sf.decision.guards.map((g) => (
                  <div
                    key={g.id}
                    className="flex items-center justify-between gap-2 rounded border border-border-subtle bg-surface-elevated px-2.5 py-1.5"
                    title={g.reason}
                  >
                    <span className="truncate font-mono text-ink-primary">{g.id}</span>
                    <StatusPill status={g.outcome} />
                  </div>
                ))}
              </div>
              <ConfigDiffViewer
                origin={sf.decision.status === "authorized" ? "Authorized Remediation" : "Proposed Remediation"}
                resourceKind={sf.proposal.target.kind}
                resourceName={sf.proposal.target.name}
                namespace={sf.proposal.target.namespace}
                revision={sf.proposal.revision}
                provenance={sf.proposal.provenance}
                fields={sf.proposal.fields.map((f) => ({ ...f, operation: "restore" }))}
              />
            </div>
          )}
        </Panel>

        {/* Remediation & Verification */}
        <Panel title="Remediate & Verify — Saga & Recovery Hold" dense>
          {!sg ? (
            <p className="text-xs text-ink-muted">No remediation Saga triggered for this run.</p>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <IdBadge id={sg.id} keep={10} />
                <StatusPill status={sg.status} />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  <div className="text-ink-muted">Simulated PR / CI / Sync</div>
                  <div className="mt-0.5 font-mono text-ink-primary">
                    {sg.pull_request.status} / {sg.ci ?? "—"} / {sg.sync ?? "—"}
                  </div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  <div className="text-ink-muted">Applied Revision</div>
                  <div className="mt-0.5 font-mono text-ink-primary">
                    {sg.applied_revision ? sg.applied_revision.slice(0, 14) : "None"}
                  </div>
                </div>
              </div>
              {sg.verification && (
                <div className="rounded-md border border-border-subtle bg-surface-elevated p-3 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-ink-primary">Independent Verification</span>
                    <StatusPill status={sg.verification.status} />
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-ink-secondary">
                    <div>
                      Cause removed:{" "}
                      <strong className={sg.verification.cause_removed ? "text-tone-success" : "text-tone-danger"}>
                        {String(sg.verification.cause_removed)}
                      </strong>
                    </div>
                    <div>
                      Symptoms resolved:{" "}
                      <strong className={sg.verification.symptoms_resolved ? "text-tone-success" : "text-tone-danger"}>
                        {String(sg.verification.symptoms_resolved)}
                      </strong>
                    </div>
                  </div>
                  {sg.verification.window && (
                    <div className="font-mono text-[11px] text-ink-muted">
                      Hold {sg.verification.hold_seconds}s · eligible {sg.verification.window.eligible} · failed{" "}
                      {sg.verification.window.failed} · SLI {formatPct(sg.verification.window.sli)}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </Panel>
      </div>

      {/* Persisted Events & Traces */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title="Persisted Scenario Timeline" dense>
          <div className="max-h-64 space-y-1.5 overflow-y-auto text-xs">
            {[
              { kind: "scenario_launched", detail: `Mode: ${data.reasoning_mode}`, at: data.created_at },
              ...(inv?.events ?? []).map((e) => ({
                kind: e.type,
                detail: `Investigation v${e.version}`,
                at: e.at,
              })),
              ...(data.trajectory ?? []).map((e) => ({
                kind: e.tool ?? e.kind,
                detail: e.reason ?? (e.provider ? `${e.provider}` : undefined),
                at: e.at,
              })),
              ...(sg?.events ?? []).map((e) => ({
                kind: e.kind,
                detail: e.details?.status,
                at: e.at,
              })),
            ]
              .sort((a, b) => Date.parse(a.at) - Date.parse(b.at))
              .map((evt, idx) => (
                <div
                  key={`${evt.at}-${idx}`}
                  className="flex items-start justify-between gap-2 rounded border border-border-subtle bg-surface-elevated px-3 py-1.5"
                >
                  <div>
                    <span className="font-mono font-medium text-ink-primary">{formatHumanLabel(evt.kind)}</span>
                    {evt.detail && <span className="ml-2 text-ink-secondary">{evt.detail}</span>}
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-ink-muted">
                    {formatBstShort(evt.at)}
                  </span>
                </div>
              ))}
          </div>
        </Panel>

        <Panel title="Linked Distributed Traces & Extra Incidents" dense>
          <div className="space-y-3 text-xs">
            {traceIds.length === 0 ? (
              <p className="text-ink-muted">No distributed trace identifiers recorded yet for this run.</p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {traceIds.map((tid) => (
                  <Button
                    key={tid}
                    size="sm"
                    variant="secondary"
                    onClick={() => onOpenTrace(tid)}
                  >
                    Trace {tid.slice(0, 12)}… ↗
                  </Button>
                ))}
              </div>
            )}
            {data.extra_incidents.length > 0 && (
              <div className="border-t border-border-subtle pt-2">
                <div className="mb-1.5 font-medium text-ink-primary">
                  Additional Storm Incidents ({data.extra_incidents.length})
                </div>
                <div className="space-y-1">
                  {data.extra_incidents.map((ex) => (
                    <div key={ex.id} className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <StatusPill status={ex.severity} />
                        <span className="font-mono text-ink-primary">{ex.service}</span>
                        <IdBadge id={ex.id} keep={8} onClick={() => onOpenIncident(ex.id)} />
                      </div>
                      <StatusPill status={ex.status ?? "OPEN"} />
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </Panel>
      </div>

      {/* Untrusted Signal Inspection Drawer */}
      <Drawer
        open={Boolean(drawerSignal)}
        onClose={() => setDrawerSignal(null)}
        title={drawerSignal ? `Signal Evidence: ${drawerSignal.id}` : "Signal Evidence"}
        subtitle={drawerSignal ? `${drawerSignal.source} · ${drawerSignal.locator}` : undefined}
      >
        {drawerSignal && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <StatusPill status={drawerSignal.kind} tone="info" />
              <ProvenanceBadge provenance={drawerSignal.provenance} />
              <span className="font-mono text-ink-secondary">{formatBst(drawerSignal.at)}</span>
            </div>
            <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-2.5 text-ink-primary">
              Untrusted telemetry payload rendered strictly as escaped plain text.
            </div>
            <pre className="overflow-x-auto rounded-lg border border-border-subtle bg-canvas p-3 font-mono text-[11px] text-ink-primary">
              {JSON.stringify(drawerSignal.attributes, null, 2)}
            </pre>
          </div>
        )}
      </Drawer>
    </div>
  );
}
