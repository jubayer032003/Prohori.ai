import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ExternalLink, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import { integrationsApi } from "../api/integrations";
import { Button } from "../components/ui/Button";
import { ConfigDiffViewer } from "../components/ui/ConfigDiffViewer";
import { Drawer } from "../components/ui/Drawer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, ProvenanceBadge, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBst, formatBstShort, formatHumanLabel, formatPct } from "../lib/format";
import type { NavKey } from "../layouts/nav";
import type { Signal } from "../types/investigation";

type WorkspaceTab =
  | "overview"
  | "evidence"
  | "root-cause"
  | "ai"
  | "safety"
  | "remediation"
  | "verification"
  | "audit";

const TABS: Array<{ key: WorkspaceTab; label: string }> = [
  { key: "overview", label: "Overview" },
  { key: "evidence", label: "Evidence" },
  { key: "root-cause", label: "Root Cause" },
  { key: "ai", label: "AI Investigation" },
  { key: "safety", label: "Safety" },
  { key: "remediation", label: "Remediation" },
  { key: "verification", label: "Verification" },
  { key: "audit", label: "Audit Timeline" },
];

export function IncidentWorkspace({
  incidentId,
  onBack,
  onNavigate,
  onOpenTrace,
}: {
  incidentId: string;
  onBack: () => void;
  onNavigate: (nav: NavKey) => void;
  onOpenTrace: (traceId: string) => void;
}) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<WorkspaceTab>("overview");
  const [rationale, setRationale] = useState(
    "Verified linked evidence and operational safety constraints.",
  );
  const [selectedCandidate, setSelectedCandidate] = useState("");
  const [drawerSignal, setDrawerSignal] = useState<Signal | null>(null);
  const [drawerEvidenceId, setDrawerEvidenceId] = useState<string | null>(null);

  const incident = useQuery({
    queryKey: ["incident-detail", incidentId],
    queryFn: () => api.incident(incidentId),
    refetchInterval: 6000,
  });
  const investigations = useQuery({
    queryKey: ["incident-investigations", incidentId],
    queryFn: () => api.investigations(incidentId),
    refetchInterval: 6000,
  });
  const evaluation = useQuery({
    queryKey: ["incident-evaluation", incident.data?.evaluation_id],
    queryFn: () => api.evaluation(incident.data!.evaluation_id!),
    enabled: Boolean(incident.data?.evaluation_id),
  });
  const safetyList = useQuery({
    queryKey: ["safety-evaluations"],
    queryFn: api.safetyEvaluations,
    refetchInterval: 6000,
  });
  const sagasList = useQuery({
    queryKey: ["remediation-sagas"],
    queryFn: api.remediationSagas,
    refetchInterval: 6000,
  });
  const agentSessions = useQuery({
    queryKey: ["agent-sessions"],
    queryFn: api.agentSessions,
    refetchInterval: 6000,
  });
  const agentStatus = useQuery({
    queryKey: ["agent-status"],
    queryFn: api.agentStatus,
    refetchInterval: 8000,
  });
  const audit = useQuery({
    queryKey: ["incident-audit", incidentId],
    queryFn: () => api.auditEvents({ limit: 80, aggregate_id: incidentId }),
    refetchInterval: 10000,
  });
  const evidenceDetail = useQuery({
    queryKey: ["evidence-detail", drawerEvidenceId],
    queryFn: () => api.evidenceDetail(drawerEvidenceId!),
    enabled: Boolean(drawerEvidenceId),
  });
  const learningRetrievals = useQuery({
    queryKey: ["incident-learning-retrievals", incidentId],
    queryFn: () => api.learningRetrievals({ incident_id: incidentId, limit: 20 }),
    refetchInterval: 12000,
  });
  const postIncidentReview = useQuery({
    queryKey: ["incident-post-review", incidentId],
    queryFn: () => api.postIncidentReview(incidentId),
    enabled: Boolean(incidentId),
    refetchInterval: 15000,
  });

  const matchingSafety = useMemo(
    () => (safetyList.data ?? []).filter((s) => s.proposal.incident_id === incidentId),
    [safetyList.data, incidentId],
  );
  const latestSafety = matchingSafety[0];
  const matchingSaga = useMemo(
    () => (sagasList.data ?? []).find((s) => s.authorization.incident_id === incidentId),
    [sagasList.data, incidentId],
  );
  const matchingAgent = useMemo(
    () => (agentSessions.data ?? []).find((s) => s.incident_id === incidentId),
    [agentSessions.data, incidentId],
  );
  const agentTrajectory = useQuery({
    queryKey: ["agent-trajectory", matchingAgent?.id],
    queryFn: () => api.agentTrajectory(matchingAgent!.id),
    enabled: Boolean(matchingAgent?.id),
    refetchInterval: 6000,
  });

  const refreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["incident-detail", incidentId] });
    void queryClient.invalidateQueries({ queryKey: ["incident-investigations", incidentId] });
    void queryClient.invalidateQueries({ queryKey: ["safety-evaluations"] });
    void queryClient.invalidateQueries({ queryKey: ["remediation-sagas"] });
    void queryClient.invalidateQueries({ queryKey: ["agent-sessions"] });
    void queryClient.invalidateQueries({ queryKey: ["incident-audit", incidentId] });
  };

  const runInvestigate = useMutation({
    mutationFn: () => api.investigate(incidentId),
    onSuccess: () => {
      toast.push({ title: "Deterministic investigation completed", tone: "success" });
      refreshAll();
    },
    onError: (err) => {
      toast.push({
        title: "Investigation failed",
        detail: err instanceof Error ? err.message : "Backend error",
        tone: "error",
      });
    },
  });

  const reviewAttribution = useMutation({
    mutationFn: ({ action, version }: { action: "confirm" | "correct" | "reject"; version: number }) =>
      api.reviewAttribution(
        incidentId,
        action,
        { version, rationale, candidate_id: action === "correct" ? selectedCandidate : null },
        token,
      ),
    onSuccess: () => {
      toast.push({ title: "Attribution review recorded", tone: "success" });
      refreshAll();
    },
    onError: (err) => {
      toast.push({
        title: "Review rejected",
        detail: err instanceof Error ? err.message : "Backend refused request",
        tone: "error",
      });
    },
  });

  const startAgent = useMutation({
    mutationFn: () => api.agentStart(incidentId, token),
    onSuccess: () => {
      toast.push({ title: "Bounded AI agent queued", tone: "info" });
      refreshAll();
    },
    onError: (err) => {
      toast.push({
        title: "Agent start blocked",
        detail: err instanceof Error ? err.message : "Check Emergency Stop or token",
        tone: "error",
      });
    },
  });

  const proposeSafety = useMutation({
    mutationFn: () => api.safetyProposal(incidentId, token),
    onSuccess: () => {
      toast.push({ title: "Safety guards evaluated", tone: "info" });
      refreshAll();
    },
    onError: (err) => {
      toast.push({
        title: "Safety proposal refused",
        detail: err instanceof Error ? err.message : "Attribution must be confirmed first",
        tone: "error",
      });
    },
  });

  const approveSafety = useMutation({
    mutationFn: (action: "approve" | "reject") =>
      api.safetyApproval(
        latestSafety!.id,
        { version: latestSafety!.version, action, rationale },
        token,
      ),
    onSuccess: (_, action) => {
      toast.push({ title: `Safety proposal ${action}d`, tone: action === "approve" ? "success" : "info" });
      refreshAll();
    },
    onError: (err) => {
      toast.push({
        title: "Approval error",
        detail: err instanceof Error ? err.message : "Conflict or unauthorized",
        tone: "error",
      });
    },
  });

  const executeSaga = useMutation({
    mutationFn: () => api.remediationStart(latestSafety!.id, token, true),
    onSuccess: () => {
      toast.push({ title: "Remediation Saga queued", tone: "success" });
      refreshAll();
    },
    onError: (err) => {
      toast.push({
        title: "Execution refused",
        detail: err instanceof Error ? err.message : "Safety revalidation failed",
        tone: "error",
      });
    },
  });

  const reviewSaga = useMutation({
    mutationFn: (action: "approve" | "reject" | "close") =>
      api.remediationReview(
        matchingSaga!.id,
        { version: matchingSaga!.version, action, rationale },
        token,
      ),
    onSuccess: () => {
      toast.push({ title: "Saga review applied", tone: "success" });
      refreshAll();
    },
    onError: (err) => {
      toast.push({
        title: "Saga action failed",
        detail: err instanceof Error ? err.message : "Backend refused transition",
        tone: "error",
      });
    },
  });

  const verifyAppRecovery = useMutation({
    mutationFn: (appId: string) => integrationsApi.verifyRecovery(appId, token),
    onSuccess: (res) => {
      toast.push({
        title: res.symptoms_recovered ? "Observed recovery verified" : "Recovery check recorded",
        tone: res.symptoms_recovered ? "success" : "info",
      });
      refreshAll();
    },
    onError: (err) => {
      toast.push({
        title: "Recovery verification failed",
        detail: err instanceof Error ? err.message : "Backend refused request",
        tone: "error",
      });
    },
  });

  if (incident.isPending) {
    return <SkeletonBlock rows={6} />;
  }
  if (incident.isError) {
    return (
      <div className="space-y-4">
        <Button size="sm" variant="secondary" icon={<ArrowLeft className="size-3.5" />} onClick={onBack}>
          Back to Incidents
        </Button>
        <ErrorState error={incident.error} onRetry={() => void incident.refetch()} title="Failed to load incident" />
      </div>
    );
  }

  const inc = incident.data!;
  const inv = investigations.data?.[0];
  const proposedCandidate = inv?.decision?.candidates.find((c) => c.id === inv.decision?.proposal);
  const eligibleCandidates = inv?.decision?.candidates.filter((c) => c.eligible) ?? [];
  const impact = inc.impact as Record<string, unknown> | undefined;
  const userErr = typeof impact?.user_error_rate === "string" ? formatPct(impact.user_error_rate) : "—";
  const retryAmp = typeof impact?.load_amplification === "string" ? `${Number(impact.load_amplification).toFixed(2)}x` : "—";
  const remediationEligible = latestSafety?.decision.status === "authorized";

  return (
    <div className="space-y-5">
      {/* Persistent Incident Header */}
      <div className="rounded-lg border border-border-subtle bg-surface p-4 space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" variant="ghost" icon={<ArrowLeft className="size-3.5" />} onClick={onBack}>
                Incidents
              </Button>
              <StatusPill status={inc.severity} />
              <StatusPill status={inc.status ?? "DETECTED"} />
              <IdBadge id={inc.id} keep={12} />
              {inc.application_id ? (
                <StatusPill status={`Connected App: ${inc.logical_service ?? inc.service}`} tone="info" />
              ) : (
                <ProvenanceBadge provenance="specification-derived" />
              )}
            </div>
            <h1 className="text-lg font-semibold text-ink-primary">
              {inc.logical_service ?? inc.service} · {formatHumanLabel(inc.condition)}
            </h1>
            <p className="text-xs text-ink-secondary">
              Detected {formatBst(inc.detected_at)} · Route {inc.route ?? "all"} · Attribution{" "}
              <strong className="text-ink-primary">{inc.attribution}</strong> · Remediation{" "}
              <strong className="text-ink-primary">
                {matchingSaga
                  ? matchingSaga.status
                  : remediationEligible
                    ? "Authorized"
                    : "Not authorized"}
              </strong>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {!token && <OperatorTokenBar compact />}
            <Button size="sm" variant="secondary" onClick={refreshAll}>
              Refresh
            </Button>
          </div>
        </div>

        {/* Workspace Tab Bar */}
        <div className="flex flex-wrap gap-1 border-t border-border-subtle pt-3" role="tablist" aria-label="Incident workspace sections">
          {TABS.map((t) => (
            <button
              key={t.key}
              type="button"
              role="tab"
              aria-selected={tab === t.key}
              onClick={() => setTab(t.key)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                tab === t.key
                  ? "bg-brand-soft text-brand ring-1 ring-brand/30"
                  : "text-ink-secondary hover:bg-surface-secondary hover:text-ink-primary"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Shared Rationale Input for Operator Decisions */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border-subtle bg-surface-elevated px-4 py-2.5 text-xs">
        <label className="flex flex-1 items-center gap-2">
          <span className="shrink-0 font-medium text-ink-primary">Operator Rationale:</span>
          <input
            type="text"
            value={rationale}
            onChange={(e) => setRationale(e.target.value)}
            maxLength={500}
            className="w-full max-w-2xl rounded-md border border-border-subtle bg-canvas px-2.5 py-1 text-xs text-ink-primary"
          />
        </label>
        <span className="font-mono text-[11px] text-ink-muted">
          Autonomy: {agentStatus.data?.controls.effective_autonomy ?? "L0"}
        </span>
      </div>

      {/* TAB 1: Overview */}
      {tab === "overview" && (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard label="User Error Rate" value={userErr} tone="danger" />
            <MetricCard label="Load Amplification" value={retryAmp} tone="info" />
            <MetricCard
              label="Evidence Linked"
              value={inc.evidence_count ?? inc.evidence_ids?.length ?? 0}
              hint="Click Evidence tab to inspect"
              onClick={() => setTab("evidence")}
            />
            <MetricCard
              label="Latest Verification"
              value={matchingSaga?.verification?.status ?? "Pending"}
              tone={matchingSaga?.verification?.status === "verified_recovery" ? "success" : "neutral"}
              onClick={() => setTab("verification")}
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Causal Summary" dense>
              {!inv ? (
                <div className="space-y-2 text-xs">
                  <p className="text-ink-secondary">No investigation recorded yet for this incident.</p>
                  <Button
                    size="sm"
                    variant="primary"
                    loading={runInvestigate.isPending}
                    onClick={() => runInvestigate.mutate()}
                  >
                    Run Investigation
                  </Button>
                </div>
              ) : proposedCandidate ? (
                <div className="space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-ink-primary">
                      {proposedCandidate.target} · {proposedCandidate.mechanism}
                    </span>
                    <StatusPill status={inv.status} />
                  </div>
                  <p className="text-ink-secondary">{inv.decision?.reason}</p>
                  <Button size="sm" variant="secondary" onClick={() => setTab("root-cause")}>
                    Inspect Diff &amp; Candidates
                  </Button>
                </div>
              ) : (
                <div className="space-y-2 text-xs text-tone-warning">
                  <div className="flex items-center gap-1.5 font-semibold">
                    <ShieldAlert className="size-4" /> Attribution Abstained ({inv.status})
                  </div>
                  <p className="text-ink-secondary">{inv.decision?.reason}</p>
                  {inv.decision?.candidates?.[0] && (
                    <div className="rounded border border-border-subtle bg-surface-elevated p-2.5 text-ink-primary">
                      <div className="font-mono font-semibold">
                        Leading Mechanism: {inv.decision.candidates[0].target ?? inc.service} ·{" "}
                        {formatHumanLabel(inv.decision.candidates[0].mechanism)}
                      </div>
                      <p className="mt-1 text-ink-secondary">
                        {inv.decision.candidates[0].reasons.join(" · ")}
                      </p>
                      <p className="mt-1 text-[11px] text-ink-muted">
                        Recommended action: Inspect linked error logs/traces, resolve the{" "}
                        {formatHumanLabel(inv.decision.candidates[0].mechanism)} condition in the
                        application, and verify recovery on the Verification tab.
                      </p>
                    </div>
                  )}
                </div>
              )}
            </Panel>

            <Panel title="Operational Status & Actions" dense>
              <div className="space-y-2 text-xs text-ink-secondary">
                <p>
                  Evaluation: {inc.evaluation_id ? <IdBadge id={inc.evaluation_id} keep={10} /> : "None"}
                </p>
                <p>
                  Safety Decision:{" "}
                  {latestSafety ? (
                    <StatusPill status={latestSafety.decision.status} />
                  ) : (
                    "Not evaluated"
                  )}
                </p>
                <p>
                  Remediation Saga:{" "}
                  {matchingSaga ? (
                    <StatusPill status={matchingSaga.status} />
                  ) : (
                    "None"
                  )}
                </p>
                <div className="flex flex-wrap gap-2 pt-2">
                  {!matchingAgent && (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!token || startAgent.isPending}
                      loading={startAgent.isPending}
                      onClick={() => startAgent.mutate()}
                    >
                      Investigate with AI
                    </Button>
                  )}
                  {inv && ["proposed", "abstained"].includes(inv.status) && inv.decision?.proposal && (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!token || reviewAttribution.isPending}
                      onClick={() =>
                        reviewAttribution.mutate({ action: "confirm", version: inv.version })
                      }
                    >
                      Confirm Attribution
                    </Button>
                  )}
                  {inc.status === "ATTRIBUTED" && !latestSafety && (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!token || proposeSafety.isPending}
                      onClick={() => proposeSafety.mutate()}
                    >
                      Evaluate Safety
                    </Button>
                  )}
                  {latestSafety?.approval?.status === "pending" && (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!token || approveSafety.isPending}
                      onClick={() => approveSafety.mutate("approve")}
                    >
                      Approve Remediation
                    </Button>
                  )}
                  {remediationEligible && !matchingSaga && (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!token || executeSaga.isPending}
                      onClick={() => executeSaga.mutate()}
                    >
                      Execute Simulated Fix
                    </Button>
                  )}
                  {matchingSaga?.status === "verified" && (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!token || reviewSaga.isPending}
                      onClick={() => reviewSaga.mutate("close")}
                    >
                      Close Incident
                    </Button>
                  )}
                </div>
              </div>
            </Panel>
          </div>

          <Panel
            dense
            title={`Historical Operational Knowledge (${learningRetrievals.data?.items?.length ?? 0} retrieved)`}
            subtitle="Advisory Context Only — historical knowledge is never counted as current incident evidence and never bypasses validation or safety guards."
            aside={
              <Button size="sm" variant="secondary" onClick={() => onNavigate("learning")}>
                Open Learning Workspace
              </Button>
            }
          >
            {!(learningRetrievals.data?.items?.length) ? (
              <p className="text-xs text-ink-muted">
                No prior operational knowledge entries matched this investigation context.
              </p>
            ) : (
              <div className="space-y-2 text-xs">
                {learningRetrievals.data.items.map((ret) => (
                  <div
                    key={ret.id}
                    className="rounded border border-border-subtle bg-surface-elevated p-3 space-y-1.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusPill status={ret.outcome} />
                        <span className="font-mono font-semibold text-ink-primary">
                          {formatHumanLabel(ret.mechanism ?? "unknown")} (v{ret.knowledge_version})
                        </span>
                        <span className="rounded bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] text-tone-warning">
                          Historical Advisory
                        </span>
                      </div>
                      {ret.trace_id && (
                        <button
                          type="button"
                          onClick={() => onOpenTrace(ret.trace_id!)}
                          className="inline-flex items-center gap-1 font-mono text-[11px] text-brand hover:underline"
                        >
                          Learn Trace <ExternalLink className="size-3" />
                        </button>
                      )}
                    </div>
                    <p className="text-ink-secondary">{ret.retrieval_reason}</p>
                    <div className="flex flex-wrap gap-3 font-mono text-[11px] text-ink-muted">
                      <span>Matched: {ret.matching_features?.join(", ") || "none"}</span>
                      {ret.source_incident_id && (
                        <span>Historical Source Incident: {ret.source_incident_id}</span>
                      )}
                      {ret.ordering_changed && <span className="text-brand">Guided candidate priority</span>}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>

          {postIncidentReview.data && (
            <Panel
              dense
              title="R14 Post-Incident Review"
              subtitle={`Generated ${formatBstShort(postIncidentReview.data.generated_at)} · Model retraining: ${String(postIncidentReview.data.model_retraining)}`}
              aside={<ProvenanceBadge provenance={postIncidentReview.data.provenance} />}
            >
              <div className="grid gap-3 md:grid-cols-3 text-xs">
                <div className="rounded border border-border-subtle bg-surface-elevated p-3 space-y-1">
                  <div className="font-semibold text-ink-primary">Evidence-Path Validity</div>
                  <StatusPill status={postIncidentReview.data.evidence_path_validity.status} />
                  {postIncidentReview.data.evidence_path_validity.missing_components.length > 0 && (
                    <div className="font-mono text-[11px] text-tone-warning">
                      Missing: {postIncidentReview.data.evidence_path_validity.missing_components.join(", ")}
                    </div>
                  )}
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-3 space-y-1">
                  <div className="font-semibold text-ink-primary">Attribution & Reviews</div>
                  <div className="text-ink-secondary">
                    Reason: {postIncidentReview.data.attribution_summary.decision_reason ?? "pending"}
                  </div>
                  <div className="font-mono text-[11px] text-ink-muted">
                    Human reviews: {postIncidentReview.data.attribution_summary.review_count}
                  </div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-3 space-y-1">
                  <div className="font-semibold text-ink-primary">Knowledge Impact</div>
                  <div className="font-mono text-ink-secondary">
                    Retrieved: {postIncidentReview.data.learning_context.historical_retrievals_count} · Created:{" "}
                    {postIncidentReview.data.learning_context.knowledge_created_count}
                  </div>
                  <div className="text-[11px] text-ink-muted">
                    {postIncidentReview.data.learning_context.note}
                  </div>
                </div>
              </div>
            </Panel>
          )}
        </div>
      )}

      {/* TAB 2: Evidence */}
      {tab === "evidence" && (
        <div className="space-y-4">
          <Panel
            title="Source Coverage & Evidence References"
            subtitle="Missing or unavailable evidence sources remain explicit."
            dense
          >
            {inv?.correlation?.coverage?.length ? (
              <div className="mb-4 grid gap-2 sm:grid-cols-3 lg:grid-cols-5">
                {inv.correlation.coverage.map((cov) => (
                  <div key={cov.source} className="rounded border border-border-subtle bg-surface-elevated p-2.5 text-xs">
                    <div className="flex items-center justify-between gap-1">
                      <span className="font-mono font-medium text-ink-primary">{cov.source}</span>
                      <StatusPill status={cov.status} />
                    </div>
                    <div className="mt-1 text-[11px] text-ink-muted">
                      {cov.count} records {cov.reason ? `· ${cov.reason}` : ""}
                    </div>
                  </div>
                ))}
              </div>
            ) : null}

            {inv?.correlation?.signals?.length ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-border-subtle text-[11px] uppercase text-ink-muted">
                      <th className="py-2 pr-3">Kind</th>
                      <th className="py-2 pr-3">Evidence ID</th>
                      <th className="py-2 pr-3">Service</th>
                      <th className="py-2 pr-3">Source &amp; Locator</th>
                      <th className="py-2 pr-3">Timestamp (BST)</th>
                      <th className="py-2 text-right">Inspect</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-subtle">
                    {inv.correlation.signals.map((sig) => (
                      <tr key={sig.id} className="hover:bg-surface-elevated">
                        <td className="py-2 pr-3"><StatusPill status={sig.kind} tone="info" /></td>
                        <td className="py-2 pr-3"><IdBadge id={sig.id} keep={10} /></td>
                        <td className="py-2 pr-3 font-mono text-ink-primary">{sig.service}</td>
                        <td className="py-2 pr-3 font-mono text-[11px] text-ink-secondary">{sig.source} · {sig.locator}</td>
                        <td className="py-2 pr-3 font-mono text-[11px] text-ink-secondary">{formatBstShort(sig.at)}</td>
                        <td className="py-2 text-right">
                          <Button size="sm" variant="ghost" onClick={() => setDrawerSignal(sig)}>
                            View Payload
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {(inc.evidence_ids ?? []).slice(0, 30).map((eid) => (
                  <button
                    key={eid}
                    type="button"
                    onClick={() => setDrawerEvidenceId(eid)}
                    className="rounded border border-border-subtle bg-surface-elevated px-2 py-1 font-mono text-xs text-ink-primary hover:border-brand/50"
                  >
                    {eid}
                  </button>
                ))}
              </div>
            )}
          </Panel>
        </div>
      )}

      {/* TAB 3: Root Cause */}
      {tab === "root-cause" && (
        <Panel title="Root Cause Analysis & Operator Attribution Review" dense>
          {!inv ? (
            <EmptyState
              title="No attribution analysis yet"
              description="Trigger deterministic investigation to compare observed changes against linked failure mechanisms."
              action={
                <Button size="sm" variant="primary" onClick={() => runInvestigate.mutate()}>
                  Run Investigation
                </Button>
              }
            />
          ) : (
            <div className="space-y-4 text-xs">
              {!!inv.decision?.candidates.length && (
                <div className="grid gap-3 md:grid-cols-2">
                  {inv.decision.candidates.map((cand) => {
                    const chg = inv.correlation?.changes.find((c) => c.id === cand.change_id);
                    const isProposed = cand.id === inv.decision?.proposal;
                    return (
                      <div
                        key={cand.id}
                        className={`rounded-lg border p-3.5 space-y-2.5 ${
                          isProposed
                            ? "border-brand/40 bg-brand-soft/30"
                            : "border-border-subtle bg-surface-elevated"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-semibold text-ink-primary">
                            {cand.target ?? "Unknown target"} · {cand.mechanism}
                          </span>
                          <StatusPill status={cand.eligible ? "eligible" : "rejected"} tone={cand.eligible ? "success" : "danger"} />
                        </div>
                        <ul className="list-disc space-y-0.5 pl-4 text-ink-secondary">
                          {cand.reasons.map((r) => (
                            <li key={r}>{r}</li>
                          ))}
                          {cand.missing.map((m) => (
                            <li key={m} className="text-tone-warning">Missing: {m}</li>
                          ))}
                        </ul>
                        {cand.fields.length > 0 && (
                          <ConfigDiffViewer
                            origin="Historical Change"
                            resourceKind={chg?.object.kind}
                            resourceName={cand.target ?? chg?.object.name}
                            namespace={chg?.object.namespace}
                            source={chg?.source}
                            revision={chg?.id}
                            fields={cand.fields}
                          />
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {["proposed", "abstained", "more_evidence_requested"].includes(inv.status) && (
                <div className="flex flex-wrap items-center gap-2 border-t border-border-subtle pt-3">
                  {inv.decision?.proposal && (
                    <Button
                      size="sm"
                      variant="primary"
                      disabled={!token || reviewAttribution.isPending}
                      onClick={() => reviewAttribution.mutate({ action: "confirm", version: inv.version })}
                    >
                      Confirm Attribution
                    </Button>
                  )}
                  {eligibleCandidates.length > 0 && (
                    <>
                      <select
                        value={selectedCandidate}
                        onChange={(e) => setSelectedCandidate(e.target.value)}
                        className="rounded border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
                      >
                        <option value="">Select alternative candidate…</option>
                        {eligibleCandidates.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.target} · {c.mechanism}
                          </option>
                        ))}
                      </select>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={!token || !selectedCandidate || reviewAttribution.isPending}
                        onClick={() => reviewAttribution.mutate({ action: "correct", version: inv.version })}
                      >
                        Correct &amp; Record Learn
                      </Button>
                    </>
                  )}
                  <Button
                    size="sm"
                    variant="danger"
                    disabled={!token || reviewAttribution.isPending}
                    onClick={() => reviewAttribution.mutate({ action: "reject", version: inv.version })}
                  >
                    Reject Attribution
                  </Button>
                </div>
              )}
            </div>
          )}
        </Panel>
      )}

      {/* TAB 4: AI Investigation */}
      {tab === "ai" && (
        <Panel
          title="AI Agent Investigation"
          aside={
            !matchingAgent && (
              <Button
                size="sm"
                variant="primary"
                disabled={!token || startAgent.isPending}
                loading={startAgent.isPending}
                onClick={() => startAgent.mutate()}
              >
                Investigate with AI
              </Button>
            )
          }
          dense
        >
          {!matchingAgent ? (
            <EmptyState
              title="No AI agent session attached"
              description="Start a bounded investigation session or open Agent Observatory for full usage telemetry."
              action={
                <Button size="sm" variant="secondary" onClick={() => onNavigate("agent")}>
                  Open Agent Observatory
                </Button>
              }
            />
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <IdBadge id={matchingAgent.id} keep={12} />
                  <StatusPill status={matchingAgent.state} />
                  <span className="font-mono text-ink-secondary">
                    {matchingAgent.provider ?? "rules"}{matchingAgent.model ? ` / ${matchingAgent.model}` : ""}
                  </span>
                </div>
                <Button size="sm" variant="ghost" icon={<ExternalLink className="size-3" />} onClick={() => onNavigate("agent")}>
                  Full Observatory
                </Button>
              </div>
              <div className="space-y-1.5">
                {(agentTrajectory.data ?? []).map((step) => (
                  <div key={`${step.version}-${step.kind}`} className="flex flex-wrap items-center justify-between gap-2 rounded border border-border-subtle bg-surface-elevated px-3 py-1.5">
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold text-ink-primary">{step.kind}</span>
                      {step.tool && <span className="font-mono text-brand">{step.tool}</span>}
                      {step.reason && <span className="text-ink-secondary">{step.reason}</span>}
                    </div>
                    <div className="flex items-center gap-2">
                      {step.trace_id && (
                        <button type="button" onClick={() => onOpenTrace(step.trace_id!)} className="font-mono text-brand hover:underline">
                          trace ↗
                        </button>
                      )}
                      <span className="font-mono text-[10px] text-ink-muted">{formatBstShort(step.at)}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Panel>
      )}

      {/* TAB 5: Safety */}
      {tab === "safety" && (
        <Panel
          title="Independent Operational Safety Guards"
          aside={
            inc.status === "ATTRIBUTED" &&
            !latestSafety && (
              <Button size="sm" variant="primary" disabled={!token || proposeSafety.isPending} onClick={() => proposeSafety.mutate()}>
                Evaluate Safety Guards
              </Button>
            )
          }
          dense
        >
          {!latestSafety ? (
            <EmptyState
              title="No safety evaluation for this incident"
              description="Confirm attribution first, then evaluate the 13-guard operational safety chain."
            />
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <IdBadge id={latestSafety.id} keep={12} />
                <StatusPill status={latestSafety.decision.status} />
              </div>
              <div className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
                {latestSafety.decision.guards.map((g, idx) => (
                  <div key={g.id} className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-ink-primary">
                        {idx + 1}. {g.id}
                      </span>
                      <StatusPill status={g.outcome} />
                    </div>
                    <p className="mt-1 text-[11px] text-ink-secondary">{g.reason}</p>
                  </div>
                ))}
              </div>
              <ConfigDiffViewer
                origin={latestSafety.decision.status === "authorized" ? "Authorized Remediation" : "Proposed Remediation"}
                resourceKind={latestSafety.proposal.target.kind}
                resourceName={latestSafety.proposal.target.name}
                namespace={latestSafety.proposal.target.namespace}
                revision={latestSafety.proposal.revision}
                provenance={latestSafety.proposal.provenance}
                fields={latestSafety.proposal.fields.map((f) => ({ ...f, operation: "restore" }))}
              />
            </div>
          )}
        </Panel>
      )}

      {/* TAB 6: Remediation */}
      {tab === "remediation" && (
        <Panel title="Remediation Saga & GitOps State" dense>
          {!matchingSaga ? (
            <EmptyState
              title="No remediation Saga executed"
              description={remediationEligible ? "Authorization is valid—click Execute Simulated Fix in Overview." : "Requires authorized safety evaluation first."}
            />
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <IdBadge id={matchingSaga.id} keep={12} />
                <StatusPill status={matchingSaga.status} />
              </div>
              <div className="grid gap-2.5 sm:grid-cols-4">
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">PR Review (Simulated)</div>
                  <div className="mt-0.5 font-mono text-ink-primary">{matchingSaga.pull_request.status}</div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">CI Checks</div>
                  <div className="mt-0.5 font-mono text-ink-primary">{matchingSaga.ci ?? "—"}</div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">Sync State</div>
                  <div className="mt-0.5 font-mono text-ink-primary">{matchingSaga.sync ?? "—"}</div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">Applied Revision</div>
                  <div className="mt-0.5 font-mono text-ink-primary">
                    {matchingSaga.applied_revision ? matchingSaga.applied_revision.slice(0, 14) : "None"}
                  </div>
                </div>
              </div>
              <ConfigDiffViewer
                origin="Applied Configuration"
                resourceKind={matchingSaga.authorization.target.kind}
                resourceName={matchingSaga.authorization.target.name}
                namespace={matchingSaga.authorization.target.namespace}
                revision={matchingSaga.applied_revision ?? matchingSaga.desired_revision}
                provenance={matchingSaga.provenance}
                fields={matchingSaga.authorization.fields.map((f) => ({ ...f, operation: "restore" }))}
              />
            </div>
          )}
        </Panel>
      )}

      {/* TAB 7: Verification */}
      {tab === "verification" && (
        <Panel
          title="Independent Recovery Verification"
          dense
          aside={
            inc.application_id && (
              <Button
                size="sm"
                variant="primary"
                disabled={!token || verifyAppRecovery.isPending}
                loading={verifyAppRecovery.isPending}
                onClick={() => verifyAppRecovery.mutate(inc.application_id!)}
              >
                Verify Observed Recovery
              </Button>
            )
          }
        >
          {inc.application_id ? (
            (() => {
              const obs = (verifyAppRecovery.data ?? inc.observed_recovery) as
                | Record<string, unknown>
                | null
                | undefined;
              if (!obs) {
                return (
                  <EmptyState
                    title="No observed recovery verification recorded yet"
                    description="After fixing or clearing the external application fault and sending healthy traffic, click Verify Observed Recovery to measure live SLI and error rate."
                  />
                );
              }
              const recovered = Boolean(obs.symptoms_recovered);
              return (
                <div className="space-y-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border-subtle bg-surface-elevated p-3">
                    <div>
                      <div className="text-[11px] uppercase tracking-wider text-ink-muted">
                        Connected Application Recovery
                      </div>
                      <div className="mt-1 font-semibold text-ink-primary">
                        {recovered
                          ? "User-visible symptoms recovered in live observed window"
                          : "Degraded or insufficient live recovery traffic observed"}
                      </div>
                    </div>
                    <StatusPill
                      status={recovered ? "symptoms_recovered" : "monitoring"}
                      tone={recovered ? "success" : "warning"}
                    />
                  </div>
                  <div className="grid gap-2 rounded border border-border-subtle bg-surface-elevated p-3 font-mono text-[11px] text-ink-secondary sm:grid-cols-4">
                    <span>Window: {String(obs.window_state ?? "unknown")}</span>
                    <span>
                      Failed: {String(obs.failed_requests ?? 0)} /{" "}
                      {String(obs.eligible_requests ?? 0)}
                    </span>
                    <span>SLI: {formatPct(typeof obs.sli === "number" ? obs.sli : null, 3)}</span>
                    <span>
                      p95: {obs.p95_ms !== null && obs.p95_ms !== undefined ? `${obs.p95_ms} ms` : "—"}
                    </span>
                  </div>
                </div>
              );
            })()
          ) : !matchingSaga?.verification ? (
            <EmptyState
              title="Recovery verification not yet recorded"
              description="Complete remediation sync first to measure independent cause removal and symptom resolution."
            />
          ) : (
            <div className="space-y-4 text-xs">
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-border-subtle bg-surface-elevated p-4">
                  <div className="text-[11px] uppercase tracking-wider text-ink-muted">Question 1</div>
                  <h3 className="mt-1 text-sm font-semibold text-ink-primary">Was the cause removed?</h3>
                  <div className="mt-2">
                    <StatusPill
                      status={matchingSaga.verification.cause_removed ? "cause_removed" : "cause_present"}
                      tone={matchingSaga.verification.cause_removed ? "success" : "danger"}
                    />
                  </div>
                </div>
                <div className="rounded-lg border border-border-subtle bg-surface-elevated p-4">
                  <div className="text-[11px] uppercase tracking-wider text-ink-muted">Question 2</div>
                  <h3 className="mt-1 text-sm font-semibold text-ink-primary">Did user-visible symptoms recover?</h3>
                  <div className="mt-2">
                    <StatusPill
                      status={
                        matchingSaga.verification.symptoms_resolved === true
                          ? "symptoms_recovered"
                          : matchingSaga.verification.symptoms_resolved === false
                            ? "symptoms_persist"
                            : "pending"
                      }
                      tone={
                        matchingSaga.verification.symptoms_resolved === true
                          ? "success"
                          : matchingSaga.verification.symptoms_resolved === false
                            ? "danger"
                            : "neutral"
                      }
                    />
                  </div>
                </div>
              </div>
              {matchingSaga.verification.window && (
                <div className="rounded border border-border-subtle bg-surface-elevated p-3 font-mono text-ink-secondary">
                  Hold: {matchingSaga.verification.hold_seconds}s · Covered:{" "}
                  {matchingSaga.verification.window.coverage_seconds}s · Eligible:{" "}
                  {matchingSaga.verification.window.eligible} · Failed:{" "}
                  {matchingSaga.verification.window.failed} · SLI:{" "}
                  {formatPct(matchingSaga.verification.window.sli)}
                </div>
              )}
              {evaluation.data && (
                <p className="text-[11px] text-ink-muted">
                  Baseline detection window ({formatBstShort(evaluation.data.evaluated_at)}):{" "}
                  {evaluation.data.window.failed}/{evaluation.data.window.eligible} failed (SLI{" "}
                  {formatPct(evaluation.data.window.sli)}).
                </p>
              )}
            </div>
          )}
        </Panel>
      )}

      {/* TAB 8: Audit Timeline */}
      {tab === "audit" && (
        <Panel title="Append-Only Incident Audit Timeline" dense>
          {audit.isPending ? (
            <SkeletonBlock rows={4} />
          ) : (audit.data?.items ?? []).length === 0 ? (
            <EmptyState title="No audit events matched this incident ID" description="Check Audit History for system-wide events." />
          ) : (
            <div className="divide-y divide-border-subtle text-xs">
              {audit.data!.items.map((evt) => (
                <div key={evt.event_id} className="flex flex-wrap items-start justify-between gap-2 py-2.5">
                  <div>
                    <div className="font-mono font-semibold text-ink-primary">
                      #{evt.sequence} · {evt.event_type} (v{evt.aggregate_version})
                    </div>
                    <div className="mt-0.5 text-[11px] text-ink-secondary">
                      Correlation: {evt.correlation_id}
                    </div>
                  </div>
                  <span className="font-mono text-[11px] text-ink-muted">
                    {formatBst(evt.occurred_at)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </Panel>
      )}

      {/* Signal / Evidence Drawer */}
      <Drawer
        open={Boolean(drawerSignal || drawerEvidenceId)}
        onClose={() => {
          setDrawerSignal(null);
          setDrawerEvidenceId(null);
        }}
        title={drawerSignal ? `Signal ${drawerSignal.id}` : `Evidence ${drawerEvidenceId ?? ""}`}
        subtitle={drawerSignal ? `${drawerSignal.source} · ${drawerSignal.locator}` : undefined}
      >
        {drawerSignal ? (
          <pre className="overflow-x-auto rounded-lg border border-border-subtle bg-canvas p-3 font-mono text-xs text-ink-primary">
            {JSON.stringify(drawerSignal, null, 2)}
          </pre>
        ) : evidenceDetail.isPending ? (
          <SkeletonBlock rows={3} />
        ) : evidenceDetail.data ? (
          <pre className="overflow-x-auto rounded-lg border border-border-subtle bg-canvas p-3 font-mono text-xs text-ink-primary">
            {JSON.stringify(evidenceDetail.data, null, 2)}
          </pre>
        ) : null}
      </Drawer>
    </div>
  );
}
