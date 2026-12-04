import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { StatusPill } from "../components/ui/StatusPill";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import type { OperationalTrace } from "../types/api";

const bst = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

const pct = (v: string | null | undefined) =>
  v == null ? "Unavailable" : `${(Number(v) * 100).toFixed(2)}%`;

const fieldCls = "rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200";
const btnCls =
  "rounded bg-emerald-500/20 px-3 py-1.5 text-xs font-medium text-emerald-200 ring-1 ring-emerald-500/30 hover:bg-emerald-500/30 disabled:cursor-not-allowed disabled:opacity-40";
const warnBtnCls =
  "rounded bg-amber-500/15 px-3 py-1.5 text-xs font-medium text-amber-200 ring-1 ring-amber-500/30 hover:bg-amber-500/25 disabled:cursor-not-allowed disabled:opacity-40";

export function ScenarioRunDetail({
  runId,
  onBack,
  onOpenRun,
}: {
  runId: string;
  onBack: () => void;
  onOpenRun: (nextRunId: string) => void;
}) {
  const { token } = useOperatorAuth();
  const queryClient = useQueryClient();
  const [rationale, setRationale] = useState(
    "Verified linked metrics, proxy UO logs, caller span, and exact configuration diff.",
  );
  const [selectedCandidateId, setSelectedCandidateId] = useState("");
  const [acceleratedReplay, setAcceleratedReplay] = useState(true);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState("");
  const [traceIdToInspect, setTraceIdToInspect] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);

  const runQuery = useQuery({
    queryKey: ["scenario-lab-run", runId],
    queryFn: () => api.scenarioLabRun(runId),
    refetchInterval: 2000,
  });

  const traceQuery = useQuery<OperationalTrace>({
    queryKey: ["operational-trace", traceIdToInspect],
    queryFn: () => api.operationalTrace(traceIdToInspect),
    enabled: /^[0-9a-f]{32}$/.test(traceIdToInspect),
    retry: false,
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
      onOpenRun(nextRun.id);
    },
    onError: (e: Error) => setActionError(e.message),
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
    onSuccess: refresh,
    onError: (e: Error) => setActionError(e.message),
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
    onSuccess: refresh,
    onError: (e: Error) => setActionError(e.message),
  });

  const setAutonomyL2 = useMutation({
    mutationFn: () =>
      api.agentControls(
        "autonomy",
        { version: runQuery.data!.controls.version, autonomy: "L2" },
        token,
      ),
    onSuccess: refresh,
    onError: (e: Error) => setActionError(e.message),
  });

  const evaluateSafety = useMutation({
    mutationFn: () => api.safetyProposal(runQuery.data!.incident!.id, token),
    onSuccess: refresh,
    onError: (e: Error) => setActionError(e.message),
  });

  const approveSafety = useMutation({
    mutationFn: (action: "approve" | "reject") => {
      const sf = runQuery.data!.safety!;
      return api.safetyApproval(sf.id, { version: sf.version, action, rationale }, token);
    },
    onSuccess: refresh,
    onError: (e: Error) => setActionError(e.message),
  });

  const startRemediation = useMutation({
    mutationFn: () =>
      api.remediationStart(runQuery.data!.safety!.id, token, acceleratedReplay),
    onSuccess: refresh,
    onError: (e: Error) => setActionError(e.message),
  });

  const reviewSaga = useMutation({
    mutationFn: (action: "approve" | "reject" | "close") => {
      const sg = runQuery.data!.saga!;
      return api.remediationReview(sg.id, { version: sg.version, action, rationale }, token);
    },
    onSuccess: refresh,
    onError: (e: Error) => setActionError(e.message),
  });

  if (runQuery.isPending) {
    return <p className="text-sm text-slate-400">Loading scenario execution {runId}…</p>;
  }
  if (runQuery.isError) {
    return (
      <div className="space-y-3">
        <button type="button" onClick={onBack} className={warnBtnCls}>
          ← Back to Scenario Lab
        </button>
        <p role="alert" className="text-sm text-red-300">
          Error loading run: {runQuery.error.message}
        </p>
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
  const selectedEvidence = inv?.correlation?.signals.find((s) => s.id === selectedEvidenceId);
  const traceIds = [
    data.replay?.trace_id,
    ev?.trace_id,
    inv?.trace_id,
    sf?.trace_id,
    sg?.trace_id,
    ...(data.trajectory.map((t) => t.trace_id).filter(Boolean) as string[]),
  ].filter((v): v is string => Boolean(v && /^[0-9a-f]{32}$/.test(v)));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={onBack} className="text-xs text-sky-300 underline">
              ← Scenario Lab
            </button>
            <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs font-bold text-white">
              Scenario {data.scenario_id}
            </span>
            <StatusPill status={data.status} />
            <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-[11px] text-slate-300">
              {data.provenance}
            </span>
            <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-[11px] text-sky-300">
              Mode: {data.reasoning_mode}
            </span>
            {data.scenario.recovery_profile && (
              <span className="rounded bg-amber-500/15 px-2 py-0.5 font-mono text-[11px] text-amber-300">
                Clock: Accelerated Development Replay (300s window)
              </span>
            )}
          </div>
          <h1 className="text-xl font-semibold text-white">{data.scenario.title}</h1>
          <p className="font-mono text-xs text-slate-400">
            Run {data.id} · Started {bst(data.created_at)} · Stage: {data.current_stage}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <OperatorTokenBar compact />
          <button
            type="button"
            disabled={!token || runAgain.isPending}
            onClick={() => runAgain.mutate()}
            className={btnCls}
          >
            {runAgain.isPending ? "Starting…" : "Run Again"}
          </button>
        </div>
      </div>

      {data.last_error && (
        <div role="alert" className="rounded-lg border border-red-500/40 bg-red-950/30 p-3 text-sm text-red-200">
          Execution error: {data.last_error}
        </div>
      )}
      {actionError && (
        <div role="alert" className="rounded-lg border border-amber-500/40 bg-amber-950/30 p-3 text-sm text-amber-200">
          {actionError}
        </div>
      )}

      {/* 8-Stage Execution Timeline */}
      <Panel title="Eight-Stage Pipeline Timeline">
        <div className="grid gap-2 sm:grid-cols-4 lg:grid-cols-8">
          {data.stages.map((stage, idx) => (
            <div
              key={stage.name}
              className="rounded-lg border border-slate-800 bg-slate-950/60 p-2.5 text-center"
            >
              <div className="text-[10px] font-mono uppercase text-slate-500">
                {idx + 1}. {stage.name}
              </div>
              <div className="mt-1.5">
                <StatusPill status={stage.state} />
              </div>
            </div>
          ))}
        </div>
      </Panel>

      {/* Operator Checkpoints & Controls */}
      <Panel
        title="Operator Checkpoints & Actions"
        aside={
          <span className="font-mono text-xs text-slate-400">
            Autonomy: {data.controls.effective_autonomy} {data.controls.stopped ? "(STOPPED)" : ""}
          </span>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-xs text-slate-400">
              Operator Rationale:
              <input
                aria-label="Operator rationale"
                className={`ml-2 w-96 max-w-full ${fieldCls}`}
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                maxLength={500}
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-2">
            {/* Agent checkpoint */}
            {ag?.checkpoint?.status === "pending" && (
              <>
                <button
                  type="button"
                  disabled={!token || respondCheckpoint.isPending || rationale.trim().length < 8}
                  onClick={() => respondCheckpoint.mutate("approve")}
                  className={btnCls}
                >
                  Approve Agent Checkpoint
                </button>
                <button
                  type="button"
                  disabled={!token || respondCheckpoint.isPending || rationale.trim().length < 8}
                  onClick={() => respondCheckpoint.mutate("reject")}
                  className={warnBtnCls}
                >
                  Reject Agent Checkpoint
                </button>
              </>
            )}

            {/* Attribution review */}
            {inv && ["proposed", "abstained", "more_evidence_requested"].includes(inv.status) && (
              <>
                {inv.decision?.proposal && (
                  <button
                    type="button"
                    disabled={!token || reviewAttribution.isPending || rationale.trim().length < 8}
                    onClick={() => reviewAttribution.mutate("confirm")}
                    className={btnCls}
                  >
                    Confirm Attribution
                  </button>
                )}
                {eligibleCandidates.length > 0 && (
                  <div className="flex items-center gap-1.5">
                    <select
                      aria-label="Correction candidate"
                      className={fieldCls}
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
                    <button
                      type="button"
                      disabled={
                        !token ||
                        !selectedCandidateId ||
                        reviewAttribution.isPending ||
                        rationale.trim().length < 8
                      }
                      onClick={() => reviewAttribution.mutate("correct")}
                      className={warnBtnCls}
                    >
                      Record Correction (Learn)
                    </button>
                  </div>
                )}
                <button
                  type="button"
                  disabled={!token || reviewAttribution.isPending || rationale.trim().length < 8}
                  onClick={() => reviewAttribution.mutate("reject")}
                  className={warnBtnCls}
                >
                  Reject Attribution
                </button>
              </>
            )}

            {/* Autonomy L2 (enable before safety proposal, or if blocked on autonomy) */}
            {inc &&
              inc.status === "ATTRIBUTED" &&
              data.scenario.requires_human_flow &&
              data.scenario_id !== "O" &&
              ["L0", "L1"].includes(data.controls.effective_autonomy) && (
                <button
                  type="button"
                  disabled={!token || setAutonomyL2.isPending}
                  onClick={() => setAutonomyL2.mutate()}
                  className={warnBtnCls}
                >
                  Enable L2 Autonomy
                </button>
              )}

            {/* Safety evaluation */}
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
                <button
                  type="button"
                  disabled={!token || evaluateSafety.isPending}
                  onClick={() => evaluateSafety.mutate()}
                  className={btnCls}
                >
                  {evaluateSafety.isPending ? "Evaluating…" : "Evaluate Safety Guards"}
                </button>
              )}

            {/* Safety approval */}
            {sf?.approval?.status === "pending" && (
              <>
                <button
                  type="button"
                  disabled={!token || approveSafety.isPending || rationale.trim().length < 8}
                  onClick={() => approveSafety.mutate("approve")}
                  className={btnCls}
                >
                  Approve Remediation Proposal
                </button>
                <button
                  type="button"
                  disabled={!token || approveSafety.isPending || rationale.trim().length < 8}
                  onClick={() => approveSafety.mutate("reject")}
                  className={warnBtnCls}
                >
                  Reject Proposal
                </button>
              </>
            )}

            {/* Start remediation */}
            {sf?.decision.status === "authorized" && !sg && data.scenario.recovery_profile && (
              <div className="flex flex-wrap items-center gap-2">
                <label className="flex items-center gap-1.5 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={acceleratedReplay}
                    onChange={(e) => setAcceleratedReplay(e.target.checked)}
                  />
                  Accelerated Development Replay (300s hold)
                </label>
                <button
                  type="button"
                  disabled={!token || startRemediation.isPending}
                  onClick={() => startRemediation.mutate()}
                  className={btnCls}
                >
                  {startRemediation.isPending ? "Starting…" : "Start Authorized Remediation"}
                </button>
              </div>
            )}

            {/* Saga PR approval & closure */}
            {sg?.status === "waiting_for_review" && (
              <>
                <button
                  type="button"
                  disabled={!token || reviewSaga.isPending || rationale.trim().length < 8}
                  onClick={() => reviewSaga.mutate("approve")}
                  className={btnCls}
                >
                  Approve Simulated PR &amp; Sync
                </button>
                <button
                  type="button"
                  disabled={!token || reviewSaga.isPending || rationale.trim().length < 8}
                  onClick={() => reviewSaga.mutate("reject")}
                  className={warnBtnCls}
                >
                  Reject Simulated PR
                </button>
              </>
            )}

            {sg?.status === "verified" && (
              <button
                type="button"
                disabled={!token || reviewSaga.isPending || rationale.trim().length < 8}
                onClick={() => reviewSaga.mutate("close")}
                className={btnCls}
              >
                Close Eligible Incident
              </button>
            )}
          </div>

          {!data.next_actions.length && (
            <p className="text-xs text-slate-400">
              No pending operator actions required for current state ({data.status}).
            </p>
          )}
        </div>
      </Panel>

      {/* Simple Result & Acceptance Panel */}
      <Panel
        title="Scenario Result & Independent Acceptance"
        aside={<StatusPill status={acc.status} />}
      >
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs space-y-2">
            <h3 className="font-semibold text-white">Expected Behavior</h3>
            <p className="text-slate-300">{acc.expected_summary}</p>
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 pt-1 text-slate-400">
              <dt>Incident:</dt><dd>{data.scenario.expected_incident}</dd>
              <dt>Attribution:</dt><dd>{data.scenario.expected_attribution}</dd>
              <dt>Safety:</dt><dd>{data.scenario.expected_safety}</dd>
              <dt>Remediation:</dt><dd>{data.scenario.expected_remediation}</dd>
              <dt>Verification:</dt><dd>{data.scenario.expected_verification}</dd>
            </dl>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs space-y-2">
            <h3 className="font-semibold text-white">
              Observed Behavior ({acc.passed_count}/{acc.total_count} checks)
            </h3>
            <ul className="space-y-1.5">
              {acc.checks.map((c) => (
                <li key={c.name} className="flex items-start gap-2">
                  <span
                    className={`mt-0.5 rounded px-1.5 py-0.5 font-mono text-[10px] ${
                      c.passed
                        ? "bg-emerald-500/20 text-emerald-300"
                        : "bg-red-500/20 text-red-300"
                    }`}
                  >
                    {c.passed ? "PASS" : "WAIT/FAIL"}
                  </span>
                  <div>
                    <div className="font-mono text-slate-200">{c.name}</div>
                    <div className="text-slate-400">{c.detail}</div>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </Panel>

      {/* Detailed Stage Data */}
      <div className="grid gap-4 lg:grid-cols-2">
        {/* Observe / SLO */}
        <Panel title="Observe — SLO & Exclusions">
          {!ev ? (
            <p className="text-xs text-slate-500">Waiting for evaluation…</p>
          ) : (
            <div className="space-y-2 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <span className="text-slate-500">Eligible SLI:</span>{" "}
                  <span className="font-mono text-white">{pct(ev.window.sli)}</span>
                </div>
                <div>
                  <span className="text-slate-500">Raw Attempt SLI:</span>{" "}
                  <span className="font-mono text-slate-300">{pct(ev.raw_sli)}</span>
                </div>
                <div>
                  <span className="text-slate-500">Failed / Eligible:</span>{" "}
                  <span className="font-mono text-white">
                    {ev.window.failed} / {ev.window.eligible}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">Burn / Coverage:</span>{" "}
                  <span className="font-mono text-white">
                    {ev.window.burn ? `${Number(ev.window.burn).toFixed(2)}×` : "—"} ·{" "}
                    {ev.window.coverage_seconds}s
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">Latency p99:</span>{" "}
                  <span className="font-mono text-white">
                    {ev.latency.p99 ? `${ev.latency.p99} ms` : "—"} (violated:{" "}
                    {String(ev.latency.violated)})
                  </span>
                </div>
                <div>
                  <span className="text-slate-500">Incident:</span>{" "}
                  <span className="font-mono text-white">
                    {inc ? `${inc.id} (${inc.severity} · ${inc.status})` : "None (healthy)"}
                  </span>
                </div>
              </div>
              <div className="border-t border-slate-800 pt-2">
                <div className="font-medium text-slate-400">Exclusions applied:</div>
                {ev.exclusions.map((ex) => (
                  <div key={ex.rule} className="mt-1 flex justify-between text-slate-300">
                    <span>{ex.rule}</span>
                    <span className="font-mono">
                      {ex.observations} obs · without rule {pct(ex.counterfactual.sli)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Panel>

        {/* Correlate & Attribute */}
        <Panel title="Correlate, Attribute & Learn">
          {!inv ? (
            <p className="text-xs text-slate-500">
              {data.scenario.requires_agent || data.scenario.requires_human_flow
                ? "Waiting for investigation…"
                : "Not required for this scenario."}
            </p>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono text-slate-400">{inv.id}</span>
                <StatusPill status={inv.status} />
              </div>
              {proposedCandidate ? (
                <div className="rounded border border-emerald-500/30 bg-emerald-500/5 p-2.5">
                  <div className="font-semibold text-emerald-300">
                    Proposed: {proposedCandidate.mechanism} · {proposedCandidate.target}
                  </div>
                  <div className="mt-1 text-slate-300">
                    Change: {proposedCandidate.change_id ?? "dependency"} ·{" "}
                    {proposedCandidate.evidence.length} evidence links
                  </div>
                </div>
              ) : (
                <div className="rounded border border-amber-500/30 bg-amber-500/5 p-2.5 text-amber-200">
                  Abstained ({inv.decision?.reason}): {inv.decision?.review_question}
                </div>
              )}

              {!!inv.correlation?.gaps.length && (
                <div className="text-amber-200">
                  Gaps: {inv.correlation.gaps.slice(0, 3).join("; ")}
                </div>
              )}

              {!!inv.learning?.advisories.length && (
                <div className="rounded border border-sky-500/30 bg-sky-500/5 p-2 text-sky-200">
                  Learn advisory ({inv.learning.advisories.length}):{" "}
                  {inv.learning.advisories[0]?.note}
                </div>
              )}

              {!!inv.correlation?.signals.length && (
                <div>
                  <div className="mb-1 text-slate-400">Evidence references (click to inspect):</div>
                  <div className="flex flex-wrap gap-1.5">
                    {inv.correlation.signals.slice(0, 8).map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => setSelectedEvidenceId(s.id)}
                        className="rounded border border-slate-700 px-2 py-0.5 font-mono text-[11px] text-sky-300 hover:bg-slate-800"
                      >
                        {s.kind}:{s.service}
                      </button>
                    ))}
                  </div>
                  {selectedEvidence && (
                    <pre className="mt-2 max-h-36 overflow-auto rounded bg-slate-950 p-2 text-[11px] text-slate-300">
                      {JSON.stringify(selectedEvidence, null, 2)}
                    </pre>
                  )}
                </div>
              )}
            </div>
          )}
        </Panel>

        {/* AI Agent Trajectory */}
        <Panel title="AI Agent Session & Guardrails">
          {!ag ? (
            <p className="text-xs text-slate-500">
              {data.scenario.requires_agent
                ? "Waiting for bounded agent session…"
                : "Agent not triggered for this scenario."}
            </p>
          ) : (
            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono text-slate-300">
                  {ag.id} · {ag.provider ?? "rules"} {ag.model ? `(${ag.model})` : ""}
                </span>
                <StatusPill status={ag.state} />
              </div>
              <p className="text-slate-400">
                Steps {ag.usage.steps ?? 0} · Tools {ag.usage.tool_calls ?? 0} · Rejections{" "}
                {ag.usage.errors ?? 0} · Tokens {ag.usage.actual_total_tokens ?? 0}
              </p>
              <div className="max-h-44 space-y-1 overflow-auto">
                {data.trajectory.map((evItem) => (
                  <div
                    key={evItem.version}
                    className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-800 px-2 py-1"
                  >
                    <span className="font-mono text-slate-200">
                      {evItem.step ? `S${evItem.step}` : `E${evItem.version}`}{" "}
                      {evItem.tool ?? evItem.kind}
                    </span>
                    <span className="text-slate-400">
                      {evItem.reason ?? evItem.outcome ?? evItem.provider_status ?? ""}
                      {evItem.suspicious_evidence ? " · SUSPICIOUS_FLAGGED" : ""}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Panel>

        {/* Safety & Remediation / Verification */}
        <Panel title="Decide, Remediate & Verify">
          <div className="space-y-3 text-xs">
            {sf ? (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-slate-300">
                    Safety {sf.id.slice(-10)} · {sf.proposal.target.kind}/
                    {sf.proposal.target.namespace}/{sf.proposal.target.name}
                  </span>
                  <StatusPill status={sf.decision.status} />
                </div>
                <div className="grid grid-cols-2 gap-1">
                  {sf.decision.guards.map((g) => (
                    <div
                      key={g.id}
                      className="flex items-center justify-between rounded border border-slate-800 px-2 py-1"
                    >
                      <span className="text-slate-300">{g.id}</span>
                      <span
                        className={
                          g.outcome === "pass"
                            ? "text-emerald-300"
                            : g.outcome === "block"
                              ? "text-red-300"
                              : "text-amber-300"
                        }
                      >
                        {g.outcome}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-slate-500">No safety evaluation recorded.</p>
            )}

            {sg && (
              <div className="space-y-2 border-t border-slate-800 pt-2">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-slate-300">Saga {sg.id.slice(-10)}</span>
                  <StatusPill status={sg.status} />
                </div>
                <p className="text-slate-400">
                  PR: {sg.pull_request.status} · CI: {sg.ci ?? "pending"} · Sync:{" "}
                  {sg.sync ?? "pending"}
                </p>
                {sg.verification && (
                  <div className="rounded border border-slate-800 bg-slate-950/70 p-2">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-white">Verification</span>
                      <StatusPill status={sg.verification.status} />
                    </div>
                    <p className="mt-1 text-slate-300">
                      Cause removed: {String(sg.verification.cause_removed)} · Symptoms resolved:{" "}
                      {String(sg.verification.symptoms_resolved)}
                      {sg.verification.sustaining_mechanism
                        ? ` · ${sg.verification.sustaining_mechanism}`
                        : ""}
                    </p>
                    {sg.verification.window && (
                      <p className="text-slate-400">
                        Hold {sg.verification.window.coverage_seconds}s ·{" "}
                        {sg.verification.window.eligible} eligible ·{" "}
                        {sg.verification.window.failed} failed
                      </p>
                    )}
                  </div>
                )}
              </div>
            )}

            {data.alert_groups && data.scenario_id === "O" && (
              <div className="space-y-1 border-t border-slate-800 pt-2">
                <div className="font-semibold text-white">Alert Storm Grouping</div>
                <p className="text-slate-400">
                  Groups: {data.alert_groups.groups.length} · Ungrouped:{" "}
                  {data.alert_groups.ungrouped.length}
                </p>
                {data.alert_groups.groups.map((g) => (
                  <div key={g.primary} className="rounded border border-slate-800 p-2">
                    <span className="text-emerald-300">Cause: {g.dependency}</span> ·{" "}
                    {g.members.map((m) => m.service).join(", ")}
                  </div>
                ))}
              </div>
            )}
          </div>
        </Panel>
      </div>

      {/* Distributed Trace Inspector */}
      {traceIds.length > 0 && (
        <Panel title="Operational Traces (Tempo)">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="text-slate-400">Recorded trace IDs:</span>
            {traceIds.map((tid) => (
              <button
                key={tid}
                type="button"
                onClick={() => setTraceIdToInspect(tid)}
                className="rounded border border-slate-700 px-2 py-1 font-mono text-sky-300 hover:bg-slate-800"
              >
                {tid.slice(0, 12)}…
              </button>
            ))}
          </div>
          {traceQuery.isFetching && (
            <p className="mt-2 text-xs text-slate-400">Querying Tempo trace…</p>
          )}
          {traceQuery.isError && (
            <p className="mt-2 text-xs text-amber-300">{traceQuery.error.message}</p>
          )}
          {traceQuery.data && (
            <pre className="mt-2 max-h-48 overflow-auto rounded bg-slate-950 p-3 text-[11px] text-slate-300">
              {JSON.stringify(traceQuery.data, null, 2)}
            </pre>
          )}
        </Panel>
      )}
    </div>
  );
}
