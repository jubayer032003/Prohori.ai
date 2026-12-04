import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { formatBstShort, formatHumanLabel, formatPct } from "../lib/format";

export function Learning({ onOpenIncident }: { onOpenIncident: (incidentId: string) => void }) {
  const summary = useQuery({
    queryKey: ["learning-summary"],
    queryFn: api.learningSummary,
    refetchInterval: 10000,
  });
  const corrections = useQuery({
    queryKey: ["learning-corrections"],
    queryFn: api.learningCorrections,
    refetchInterval: 10000,
  });

  const ls = summary.data;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Learning & Advisory Calibration"
        subtitle="Genuine R14 vertical slice: persists operator attribution corrections, surfaces prior corrections as advisory-only hints during correlation, and measures evidence completeness without automated retraining."
      />

      {summary.isError && <ErrorState error={summary.error} onRetry={() => void summary.refetch()} />}

      {summary.isPending ? (
        <SkeletonBlock rows={3} />
      ) : ls ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <MetricCard label="Total Investigations" value={ls.total_investigations} />
            <MetricCard
              label="Human Reviewed"
              value={ls.reviewed_count}
              hint={`${ls.confirmed_count} confirmed · ${ls.corrected_count} corrected · ${ls.rejected_count} rejected`}
              tone="info"
            />
            <MetricCard
              label="Honest Abstentions"
              value={ls.abstained_count}
              hint="Explicit missing-evidence halts"
              tone="warning"
            />
            <MetricCard
              label="Evidence Path Complete"
              value={formatPct(ls.evidence_path_completeness_rate, 1)}
              hint={`${ls.evidence_path_complete_count} / ${ls.total_investigations} complete`}
              tone="success"
            />
            <MetricCard
              label="Advisory Retrievals"
              value={ls.advisories_retrieved_count}
              hint={`${ls.correction_records_count} correction(s) · Retrain: ${String(ls.model_retraining)}`}
            />
          </div>

          <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 px-4 py-3 text-xs text-ink-primary">
            <strong>Honest R14 Scope Notice:</strong> {ls.note} Automated weight fine-tuning and confidence-score calibration curves remain scheduled for Phase 10+.
          </div>
        </>
      ) : null}

      <Panel
        dense
        title={`Persisted Operator Corrections (${corrections.data?.length ?? 0})`}
        subtitle="Recorded whenever an operator selects 'Correct Attribution (Learn)' against an eligible candidate."
      >
        {corrections.isPending ? (
          <SkeletonBlock rows={4} />
        ) : (corrections.data ?? []).length === 0 ? (
          <EmptyState
            title="No operator corrections recorded yet"
            description="Open an investigation with competing eligible candidates and submit a correction with rationale to populate advisory history."
          />
        ) : (
          <div className="space-y-3 text-xs">
            {corrections.data!.map((c) => (
              <div key={c.id} className="rounded-md border border-border-subtle bg-surface-elevated p-3.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusPill status="corrected" />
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
                <div className="flex flex-wrap gap-2 font-mono text-[11px] text-ink-muted">
                  <span>Original proposal: {c.original_proposal ?? "none"}</span>
                  <span>→ Corrected candidate: {c.corrected_candidate_id ?? "none"}</span>
                  <span>· Evidence: {c.evidence_ids.length} refs</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
