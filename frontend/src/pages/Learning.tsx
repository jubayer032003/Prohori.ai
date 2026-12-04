import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ExternalLink, Play, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { Drawer } from "../components/ui/Drawer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import {
  EmptyState,
  ErrorState,
  MetricCard,
  PageHeader,
  ProvenanceBadge,
  SkeletonBlock,
} from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBstShort, formatHumanLabel, formatPct } from "../lib/format";
import type { OperationalKnowledge } from "../types/learning";

type LearningTab = "knowledge" | "feedback" | "activity" | "evaluations";

export function Learning({
  onOpenIncident,
  onOpenTrace,
}: {
  onOpenIncident: (incidentId: string) => void;
  onOpenTrace?: (traceId: string) => void;
}) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<LearningTab>("knowledge");
  const [eligibilityFilter, setEligibilityFilter] = useState("");
  const [mechanismFilter, setMechanismFilter] = useState("");
  const [selectedKnowledgeId, setSelectedKnowledgeId] = useState<string | null>(null);
  const [invalidateRationale, setInvalidateRationale] = useState(
    "Superseded by updated operational evidence during operator review.",
  );

  const summary = useQuery({
    queryKey: ["learning-summary"],
    queryFn: api.learningSummary,
    refetchInterval: 10000,
  });
  const metrics = useQuery({
    queryKey: ["learning-metrics"],
    queryFn: api.learningMetrics,
    refetchInterval: 10000,
  });
  const corrections = useQuery({
    queryKey: ["learning-corrections"],
    queryFn: api.learningCorrections,
    refetchInterval: 10000,
  });
  const knowledge = useQuery({
    queryKey: ["learning-knowledge", eligibilityFilter, mechanismFilter],
    queryFn: () =>
      api.learningKnowledge({
        eligibility: eligibilityFilter || undefined,
        mechanism: mechanismFilter || undefined,
        limit: 60,
      }),
    refetchInterval: 10000,
  });
  const knowledgeDetail = useQuery({
    queryKey: ["learning-knowledge-detail", selectedKnowledgeId],
    queryFn: () => api.learningKnowledgeDetail(selectedKnowledgeId!),
    enabled: Boolean(selectedKnowledgeId),
  });
  const retrievals = useQuery({
    queryKey: ["learning-retrievals"],
    queryFn: () => api.learningRetrievals({ limit: 60 }),
    refetchInterval: 10000,
  });
  const evaluations = useQuery({
    queryKey: ["learning-evaluations"],
    queryFn: api.learningEvaluations,
    refetchInterval: 15000,
  });

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["learning-summary"] });
    void queryClient.invalidateQueries({ queryKey: ["learning-metrics"] });
    void queryClient.invalidateQueries({ queryKey: ["learning-corrections"] });
    void queryClient.invalidateQueries({ queryKey: ["learning-knowledge"] });
    void queryClient.invalidateQueries({ queryKey: ["learning-knowledge-detail"] });
    void queryClient.invalidateQueries({ queryKey: ["learning-retrievals"] });
    void queryClient.invalidateQueries({ queryKey: ["learning-evaluations"] });
  };

  const runEval = useMutation({
    mutationFn: () => api.learningRunEvaluation(token),
    onSuccess: (res) => {
      toast.push({
        title: `Evaluation ${res.dataset_version} completed (${res.summary.ground_truth_cases} cases)`,
        tone: "success",
      });
      invalidateAll();
    },
    onError: (err) => {
      toast.push({
        title: "Failed to run evaluation dataset",
        detail: err instanceof Error ? err.message : "Backend error",
        tone: "error",
      });
    },
  });

  const invalidateKnowledge = useMutation({
    mutationFn: ({ id, rationale }: { id: string; rationale: string }) =>
      api.learningInvalidate(id, rationale, token),
    onSuccess: () => {
      toast.push({ title: "Knowledge entry invalidated", tone: "info" });
      invalidateAll();
    },
    onError: (err) => {
      toast.push({
        title: "Invalidation failed",
        detail: err instanceof Error ? err.message : "Backend error",
        tone: "error",
      });
    },
  });

  const ls = summary.data;
  const lm = metrics.data;
  const latestEval = evaluations.data?.items?.[0] ?? null;
  const knowledgeItems: OperationalKnowledge[] = knowledge.data?.items ?? [];

  const precisionText =
    ls?.attribution_precision !== undefined && ls.attribution_precision !== null
      ? formatPct(ls.attribution_precision, 1)
      : "Undefined (0 evaluated)";
  const abstentionText =
    ls?.abstention_rate !== undefined && ls.abstention_rate !== null
      ? formatPct(ls.abstention_rate, 1)
      : ls?.total_investigations
        ? `${ls.abstained_count} abstained`
        : "Undefined";

  const bandChartData = (latestEval?.summary.confidence_evaluation.bands ?? []).map((b) => ({
    band: b.band.split(" ")[0],
    samples: b.sample_size,
    correct: b.correct_count,
  }));

  return (
    <div className="space-y-5">
      <PageHeader
        title="Learning & Attribution Calibration"
        subtitle="Evidence-grounded R14 operational learning: validates operator feedback into versioned mechanism knowledge, revalidates historical advisories against current telemetry, and measures attribution precision honestly."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {!token && <OperatorTokenBar compact />}
            <Button
              size="sm"
              variant="primary"
              disabled={!token || runEval.isPending}
              loading={runEval.isPending}
              onClick={() => runEval.mutate()}
            >
              <Play className="size-3.5" /> Run Evaluation Dataset
            </Button>
          </div>
        }
      />

      {summary.isError && <ErrorState error={summary.error} onRetry={() => void summary.refetch()} />}

      {summary.isPending ? (
        <SkeletonBlock rows={3} />
      ) : ls ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <MetricCard
              label="Human Reviewed"
              value={ls.reviewed_count}
              hint={`${ls.confirmed_count} conf · ${ls.corrected_count} corr · ${ls.rejected_count} rej`}
              tone="info"
            />
            <MetricCard
              label="Eligible Knowledge"
              value={lm?.knowledge_eligible ?? ls.eligible_knowledge_count ?? 0}
              hint={`${lm?.knowledge_ineligible ?? ls.ineligible_knowledge_count ?? 0} ineligible · ${lm?.knowledge_invalidated ?? 0} invalidated`}
              tone="success"
            />
            <MetricCard
              label="Retrievals & Reuse"
              value={lm?.knowledge_retrievals ?? ls.knowledge_retrievals_count ?? ls.advisories_retrieved_count}
              hint={`${lm?.knowledge_applied ?? ls.knowledge_applied_count ?? 0} applied · ${(lm?.knowledge_rejected_contradiction ?? 0) + (lm?.knowledge_rejected_missing_evidence ?? 0)} rejected`}
            />
            <MetricCard
              label="Attribution Precision"
              value={precisionText}
              hint={
                ls.evaluated_predictions_count
                  ? `${ls.correct_predictions_count ?? 0} / ${ls.evaluated_predictions_count} exact`
                  : "Run dataset to measure"
              }
              tone={ls.attribution_precision !== null && ls.attribution_precision !== undefined ? "success" : "neutral"}
            />
            <MetricCard
              label="Abstention Rate"
              value={abstentionText}
              hint={`${ls.abstained_count} honest missing-evidence halts`}
              tone="warning"
            />
            <MetricCard
              label="Evidence Path Complete"
              value={formatPct(ls.evidence_path_completeness_rate, 1)}
              hint={`${ls.evidence_path_complete_count} / ${ls.total_investigations} investigations`}
              tone="success"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-500/35 bg-amber-500/10 px-4 py-3 text-xs text-ink-primary">
            <div>
              <strong>Operational Boundary (model_retraining={String(ls.model_retraining)}):</strong>{" "}
              {ls.note}
            </div>
            <ProvenanceBadge provenance="specification-derived" />
          </div>
        </>
      ) : null}

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-1 border-b border-border-subtle pb-2" role="tablist" aria-label="Learning sections">
        {(
          [
            ["knowledge", `Knowledge Library (${knowledgeItems.length})`],
            ["feedback", `Human Feedback History (${corrections.data?.length ?? 0})`],
            ["activity", `Learning Activity (${retrievals.data?.count ?? 0})`],
            ["evaluations", `Evaluation & Calibration (${evaluations.data?.count ?? 0})`],
          ] as Array<[LearningTab, string]>
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
              tab === key
                ? "bg-brand-soft text-brand ring-1 ring-brand/30"
                : "text-ink-secondary hover:bg-surface-secondary hover:text-ink-primary"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* TAB 1: Knowledge Library */}
      {tab === "knowledge" && (
        <Panel
          dense
          title="Operational Knowledge Library"
          subtitle="Structured causal, negative, and recovery mechanisms derived from verified reviews. Strictly advisory context."
          aside={
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <select
                aria-label="Filter knowledge eligibility"
                value={eligibilityFilter}
                onChange={(e) => setEligibilityFilter(e.target.value)}
                className="rounded border border-border-subtle bg-canvas px-2 py-1 text-xs text-ink-primary"
              >
                <option value="">All Eligibility</option>
                <option value="ELIGIBLE">ELIGIBLE</option>
                <option value="INELIGIBLE">INELIGIBLE</option>
                <option value="SUPERSEDED">SUPERSEDED</option>
                <option value="INVALIDATED">INVALIDATED</option>
              </select>
              <input
                type="search"
                aria-label="Filter mechanism"
                placeholder="Mechanism…"
                value={mechanismFilter}
                onChange={(e) => setMechanismFilter(e.target.value)}
                className="w-40 rounded border border-border-subtle bg-canvas px-2 py-1 text-xs text-ink-primary placeholder:text-ink-muted"
              />
            </div>
          }
        >
          {knowledge.isPending ? (
            <SkeletonBlock rows={4} />
          ) : knowledgeItems.length === 0 ? (
            <EmptyState
              title="No operational knowledge entries match current filters"
              description="Confirm or correct an attribution with complete multi-signal evidence, or run a verification outcome to create reusable knowledge."
            />
          ) : (
            <div className="grid gap-3 md:grid-cols-2 text-xs">
              {knowledgeItems.map((k) => (
                <button
                  key={k.id}
                  type="button"
                  onClick={() => setSelectedKnowledgeId(k.id)}
                  className="rounded-lg border border-border-subtle bg-surface-elevated p-3.5 text-left transition hover:border-brand/50 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusPill status={k.eligibility} />
                      <span className="rounded bg-surface-secondary px-1.5 py-0.5 font-mono text-[10px] text-ink-secondary">
                        v{k.version} · {formatHumanLabel(k.knowledge_kind)}
                      </span>
                    </div>
                    <ProvenanceBadge provenance={k.provenance} />
                  </div>
                  <div className="font-mono font-semibold text-ink-primary">
                    {formatHumanLabel(k.mechanism)}
                    {k.resource_kind ? ` · ${k.resource_kind}` : ""}
                  </div>
                  <p className="text-ink-secondary line-clamp-2">{k.expected_effect}</p>
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[11px] text-ink-muted">
                    <span>Fields: {k.field_paths.join(", ") || "none"}</span>
                    <span>{formatBstShort(k.last_validated_at)}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </Panel>
      )}

      {/* TAB 2: Human Feedback History */}
      {tab === "feedback" && (
        <Panel
          dense
          title={`Human Feedback & Eligibility History (${corrections.data?.length ?? 0})`}
          subtitle="Original attributions are always preserved alongside operator decisions, rationales, and deterministic eligibility verdicts."
        >
          {corrections.isPending ? (
            <SkeletonBlock rows={4} />
          ) : (corrections.data ?? []).length === 0 ? (
            <EmptyState
              title="No human feedback recorded yet"
              description="Confirm, correct, or reject an attribution in any incident investigation to record traceable feedback."
            />
          ) : (
            <div className="space-y-3 text-xs">
              {corrections.data!.map((c) => (
                <div key={c.id} className="rounded-md border border-border-subtle bg-surface-elevated p-3.5 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusPill status={c.decision ?? "CORRECTED"} />
                      {c.eligibility && <StatusPill status={c.eligibility} />}
                      <span className="font-mono font-semibold text-ink-primary">
                        {c.service} · {formatHumanLabel(c.mechanism)}
                      </span>
                      <IdBadge id={c.incident_id} keep={8} onClick={() => onOpenIncident(c.incident_id)} />
                    </div>
                    <span className="font-mono text-[11px] text-ink-muted">
                      {c.actor} · {formatBstShort(c.corrected_at)}
                    </span>
                  </div>
                  <p className="text-ink-secondary">{c.rationale}</p>
                  {!!c.eligibility_reasons?.length && (
                    <p className="font-mono text-[11px] text-ink-muted">
                      Eligibility: {c.eligibility_reasons.join("; ")}
                    </p>
                  )}
                  <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-ink-muted">
                    <span>Original proposal: {c.original_proposal ?? "none"}</span>
                    <span>→ Selected: {c.corrected_candidate_id ?? "none"}</span>
                    <span>· Evidence refs: {c.evidence_ids.length}</span>
                    {c.knowledge_id && (
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedKnowledgeId(c.knowledge_id!);
                          setTab("knowledge");
                        }}
                        className="text-brand underline-offset-2 hover:underline"
                      >
                        Knowledge: {c.knowledge_id.slice(0, 14)}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      )}

      {/* TAB 3: Learning Activity */}
      {tab === "activity" && (
        <Panel
          dense
          title="Historical Retrieval & Revalidation Activity"
          subtitle="Tracks cross-incident knowledge retrievals, matching features, current-evidence corroboration, and rejections."
        >
          {retrievals.isPending ? (
            <SkeletonBlock rows={4} />
          ) : !(retrievals.data?.items?.length) ? (
            <EmptyState
              title="No cross-incident retrievals recorded yet"
              description="Once eligible knowledge exists, subsequent investigations automatically query relevant mechanisms and record revalidation outcomes here."
            />
          ) : (
            <div className="space-y-2.5 text-xs">
              {retrievals.data.items.map((r) => (
                <div key={r.id} className="rounded-md border border-border-subtle bg-surface-elevated p-3 space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusPill status={r.outcome} />
                      <span className="font-mono font-semibold text-ink-primary">
                        {formatHumanLabel(r.mechanism ?? "unknown")} (v{r.knowledge_version})
                      </span>
                      <IdBadge id={r.incident_id} keep={8} onClick={() => onOpenIncident(r.incident_id)} />
                    </div>
                    <div className="flex items-center gap-2 font-mono text-[11px] text-ink-muted">
                      {r.trace_id && onOpenTrace && (
                        <button
                          type="button"
                          onClick={() => onOpenTrace(r.trace_id!)}
                          className="inline-flex items-center gap-1 text-brand hover:underline"
                        >
                          Learn Trace <ExternalLink className="size-3" />
                        </button>
                      )}
                      <span>{formatBstShort(r.retrieved_at)}</span>
                    </div>
                  </div>
                  <p className="text-ink-secondary">{r.retrieval_reason}</p>
                  <div className="flex flex-wrap gap-3 font-mono text-[11px] text-ink-muted">
                    <span>Matched: {r.matching_features?.join(", ") || "none"}</span>
                    {!!r.missing_current_evidence?.length && (
                      <span className="text-tone-warning">
                        Missing current: {r.missing_current_evidence.join("; ")}
                      </span>
                    )}
                    {r.ordering_changed && <span className="text-brand">Candidate ordering updated</span>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>
      )}

      {/* TAB 4: Evaluation & Calibration */}
      {tab === "evaluations" && (
        <div className="space-y-4">
          {!latestEval ? (
            <Panel dense title="R14 Attribution Evaluation">
              <EmptyState
                title="No dataset evaluation recorded yet"
                description="Unlock operator controls and click 'Run Evaluation Dataset' to measure attribution precision, abstention rate, evidence-path completeness, and before/after reuse."
              />
            </Panel>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <MetricCard
                  label="Attribution Precision"
                  value={formatPct(latestEval.summary.attribution_precision, 1)}
                  hint={`${latestEval.summary.correct_predictions} / ${latestEval.summary.exact_predictions} exact predictions`}
                  tone="success"
                />
                <MetricCard
                  label="Coverage / Abstention"
                  value={formatPct(latestEval.summary.coverage, 1)}
                  hint={`${latestEval.summary.appropriate_abstentions} appropriate · ${latestEval.summary.inappropriate_abstentions} inappropriate`}
                  tone="info"
                />
                <MetricCard
                  label="Evidence Path Complete"
                  value={formatPct(latestEval.summary.evidence_path_completeness_rate, 1)}
                  hint={`${latestEval.summary.evidence_path_complete_count} / ${latestEval.summary.ground_truth_cases} complete`}
                />
                <MetricCard
                  label="Unsupported Attempts"
                  value={latestEval.summary.unsupported_exact_attempts}
                  hint={`Rate: ${formatPct(latestEval.summary.unsupported_attribution_rate, 1)}`}
                  tone={latestEval.summary.unsupported_exact_attempts === 0 ? "success" : "danger"}
                />
                <MetricCard
                  label="Dataset & Trace"
                  value={latestEval.dataset_version}
                  hint={latestEval.dataset_provenance}
                />
              </div>

              {latestEval.summary.before_after_comparison && (
                <Panel
                  dense
                  title="Before-and-After Learning Evaluation"
                  subtitle="Compares equal-score competing attribution before vs after ingesting a separate verified human correction."
                >
                  <div className="grid gap-3 md:grid-cols-3 text-xs">
                    <div className="rounded border border-border-subtle bg-surface-elevated p-3">
                      <div className="text-ink-muted">Baseline (Before Knowledge)</div>
                      <div className="mt-1 font-mono font-semibold text-ink-primary">
                        {latestEval.summary.before_after_comparison.baseline_outcome}
                      </div>
                      <div className="mt-1 font-mono text-[11px] text-ink-muted">
                        Order: {latestEval.summary.before_after_comparison.baseline_order.join(" → ")}
                      </div>
                    </div>
                    <div className="rounded border border-brand/30 bg-brand-soft/20 p-3">
                      <div className="text-ink-muted">Subsequent Distinct Case (With Knowledge)</div>
                      <div className="mt-1 font-mono font-semibold text-brand">
                        {latestEval.summary.before_after_comparison.post_correction_outcome ?? "abstained"}
                      </div>
                      <div className="mt-1 font-mono text-[11px] text-ink-muted">
                        Order: {latestEval.summary.before_after_comparison.post_correction_order.join(" → ")}
                      </div>
                    </div>
                    <div className="rounded border border-border-subtle bg-surface-elevated p-3 space-y-1">
                      <div className="text-ink-muted">Measured Effect</div>
                      <div className="font-mono text-ink-primary">
                        Retrieved: {String(latestEval.summary.before_after_comparison.knowledge_retrieved)} · Ordering changed:{" "}
                        {String(latestEval.summary.before_after_comparison.ordering_changed)}
                      </div>
                      <div className="font-mono text-tone-success">
                        Correct after learning: {String(latestEval.summary.before_after_comparison.correct_after_learning)}
                      </div>
                    </div>
                  </div>
                </Panel>
              )}

              <div className="grid gap-4 lg:grid-cols-2">
                <Panel
                  dense
                  title="Ordinal Confidence & Evidence Bands"
                  subtitle={latestEval.summary.confidence_evaluation.limitation}
                >
                  <div className="h-48 w-full" aria-label="Evidence quality bands chart">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={bandChartData}>
                        <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
                        <XAxis dataKey="band" tick={{ fontSize: 10, fill: "var(--text-muted)" }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: "var(--text-muted)" }} width={32} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--bg-surface)",
                            borderColor: "var(--border-subtle)",
                            fontSize: "11px",
                          }}
                        />
                        <Bar dataKey="samples" name="Cases" fill="var(--info)" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="correct" name="Expected Outcome" fill="var(--brand)" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Panel>

                <Panel dense title={`Evaluated Cases (${latestEval.cases.length})`}>
                  <div className="space-y-2 max-h-60 overflow-y-auto pr-1 text-xs">
                    {latestEval.cases.map((c) => (
                      <div key={c.case_id} className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-mono font-semibold text-ink-primary">{c.title}</span>
                          <StatusPill status={c.abstained ? "abstained" : c.supported ? "confirmed" : "failed"} />
                        </div>
                        <div className="mt-1 flex flex-wrap gap-3 font-mono text-[11px] text-ink-muted">
                          <span>Pred: {c.predicted_mechanism ?? "abstained"}</span>
                          <span>Exp: {c.expected_mechanism ?? "abstain"}</span>
                          <span>Ev-path: {c.evidence_path_status}</span>
                          <span>Knowledge: {c.knowledge_retrieved_count}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </Panel>
              </div>
            </>
          )}
        </div>
      )}

      {/* Operational Knowledge Detail Drawer */}
      <Drawer
        open={Boolean(selectedKnowledgeId)}
        onClose={() => setSelectedKnowledgeId(null)}
        title={knowledgeDetail.data ? `Operational Knowledge (${knowledgeDetail.data.id})` : "Knowledge Entry"}
        subtitle={
          knowledgeDetail.data
            ? `${formatHumanLabel(knowledgeDetail.data.mechanism)} · v${knowledgeDetail.data.version} · Advisory Context Only`
            : undefined
        }
      >
        {knowledgeDetail.isPending ? (
          <SkeletonBlock rows={4} />
        ) : knowledgeDetail.data ? (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <StatusPill status={knowledgeDetail.data.eligibility} />
              <ProvenanceBadge provenance={knowledgeDetail.data.provenance} />
              <span className="font-mono text-ink-muted">{knowledgeDetail.data.knowledge_kind}</span>
            </div>
            <p className="text-ink-primary">{knowledgeDetail.data.expected_effect}</p>

            <div className="rounded border border-border-subtle bg-surface-elevated p-3 space-y-1.5 font-mono text-[11px]">
              <div>Source Incident: {knowledgeDetail.data.source_incident_id}</div>
              <div>Resource Kind: {knowledgeDetail.data.resource_kind ?? "—"}</div>
              <div>Field Paths: {knowledgeDetail.data.field_paths.join(", ") || "—"}</div>
              <div>Response Flags: {knowledgeDetail.data.response_flags.join(", ") || "—"}</div>
              <div>Metrics: {knowledgeDetail.data.metric_patterns.join(", ") || "—"}</div>
              <div>Historical Evidence Refs: {knowledgeDetail.data.source_evidence_ids.length} (advisory reference only)</div>
            </div>

            <div>
              <h4 className="mb-1 font-semibold text-ink-primary">Applicability Conditions</h4>
              <ul className="list-disc space-y-1 pl-4 text-ink-secondary">
                {knowledgeDetail.data.applicability_conditions.map((cond) => (
                  <li key={cond}>{cond}</li>
                ))}
              </ul>
            </div>

            <div>
              <h4 className="mb-1 font-semibold text-ink-primary">Limitations & Guardrails</h4>
              <ul className="list-disc space-y-1 pl-4 text-ink-secondary">
                {knowledgeDetail.data.limitations.map((lim) => (
                  <li key={lim}>{lim}</li>
                ))}
              </ul>
            </div>

            {knowledgeDetail.data.eligibility === "ELIGIBLE" && (
              <div className="space-y-2 rounded border border-red-500/30 bg-red-500/10 p-3">
                <div className="flex items-center gap-1.5 font-semibold text-tone-danger">
                  <ShieldAlert className="size-4" /> Invalidate Outdated Knowledge
                </div>
                <input
                  type="text"
                  aria-label="Invalidation rationale"
                  value={invalidateRationale}
                  onChange={(e) => setInvalidateRationale(e.target.value)}
                  className="w-full rounded border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
                />
                <Button
                  size="sm"
                  variant="danger"
                  disabled={!token || invalidateKnowledge.isPending || invalidateRationale.trim().length < 8}
                  onClick={() =>
                    invalidateKnowledge.mutate({
                      id: knowledgeDetail.data!.id,
                      rationale: invalidateRationale,
                    })
                  }
                >
                  Invalidate Entry
                </Button>
              </div>
            )}
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
