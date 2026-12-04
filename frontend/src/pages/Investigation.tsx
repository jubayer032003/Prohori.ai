import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { ConfigDiffViewer } from "../components/ui/ConfigDiffViewer";
import { Drawer } from "../components/ui/Drawer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, PageHeader, ProvenanceBadge, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBst, formatHumanLabel } from "../lib/format";
import type { Candidate, Investigation as InvestigationResult, Signal } from "../types/investigation";

function ReviewForm({ data, refresh }: { data: InvestigationResult; refresh: () => void }) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const [rationale, setRationale] = useState("");
  const [action, setAction] = useState("confirm");
  const [candidate, setCandidate] = useState("");

  const review = useMutation({
    mutationFn: () =>
      api.reviewAttribution(
        data.incident_id,
        action,
        { version: data.version, rationale, candidate_id: action === "correct" ? candidate : null },
        token,
      ),
    onSuccess: () => {
      setRationale("");
      toast.push({ title: "Operator decision recorded", tone: "success" });
      refresh();
    },
  });

  if (!["proposed", "abstained", "more_evidence_requested"].includes(data.status)) return null;
  const eligible = data.decision?.candidates.filter((item) => item.eligible) ?? [];

  return (
    <form
      className="space-y-3 rounded-lg border border-border-subtle bg-surface-elevated p-4 text-xs"
      onSubmit={(e) => {
        e.preventDefault();
        review.mutate();
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-ink-primary">Operator Attribution Review</h3>
        {!token && <OperatorTokenBar compact />}
      </div>
      <div className="flex flex-wrap gap-3">
        <label className="grid gap-1 text-ink-secondary">
          Decision
          <select
            className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
            value={action}
            onChange={(e) => setAction(e.target.value)}
          >
            {data.decision?.proposal && <option value="confirm">Confirm proposal</option>}
            <option value="request_evidence">Request more evidence</option>
            <option value="reject">Reject attribution</option>
            {eligible.length > 0 && <option value="correct">Select alternative candidate (Learn)</option>}
          </select>
        </label>
        {action === "correct" && (
          <label className="grid gap-1 text-ink-secondary">
            Candidate
            <select
              className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
              value={candidate}
              onChange={(e) => setCandidate(e.target.value)}
            >
              <option value="">Choose eligible candidate…</option>
              {eligible.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.target} · {formatHumanLabel(item.mechanism)} · {item.change_id}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      <label className="block text-ink-secondary">
        Rationale (min 8 characters)
        <textarea
          rows={2}
          className="mt-1 w-full rounded-md border border-border-subtle bg-canvas p-2.5 text-xs text-ink-primary"
          value={rationale}
          onChange={(e) => setRationale(e.target.value)}
          maxLength={1000}
        />
      </label>
      <Button
        type="submit"
        variant="primary"
        size="sm"
        loading={review.isPending}
        disabled={
          review.isPending ||
          !token ||
          rationale.trim().length < 8 ||
          (action === "correct" && !candidate)
        }
      >
        Record Decision
      </Button>
      {review.isError && <ErrorState error={review.error} title="Review conflict or refusal" />}
    </form>
  );
}

export function Investigation({
  initialIncidentId,
  onOpenIncident,
  onOpenTrace,
}: {
  initialIncidentId?: string;
  onOpenIncident?: (incidentId: string) => void;
  onOpenTrace?: (traceId: string) => void;
}) {
  const [selectedIncident, setSelectedIncident] = useState(
    () => initialIncidentId || new URLSearchParams(window.location.search).get("incident") || "",
  );
  const [filter, setFilter] = useState("all");
  const [drawerSignal, setDrawerSignal] = useState<Signal | null>(null);

  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents, refetchInterval: 8000 });
  const incident = selectedIncident || incidents.data?.[0]?.id || "";

  const records = useQuery({
    queryKey: ["investigation", incident],
    queryFn: () => api.investigations(incident),
    enabled: Boolean(incident),
    refetchInterval: 5000,
  });
  const start = useMutation({
    mutationFn: () => api.investigate(incident),
    onSuccess: () => {
      void records.refetch();
    },
  });

  const data = records.data?.[0];
  const proposal = data?.decision?.candidates.find((c) => c.id === data.decision?.proposal);
  const winningChange = data?.correlation?.changes.find((c) => c.id === proposal?.change_id);

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI & Causal Investigations"
        subtitle="Compare causal candidates by failure mechanism, inspect exact field diffs and evidence links, and record versioned operator attribution reviews."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Incident to inspect"
              value={incident}
              onChange={(e) => setSelectedIncident(e.target.value)}
              className="rounded-md border border-border-subtle bg-surface px-2.5 py-1.5 text-xs text-ink-primary"
            >
              {(incidents.data ?? []).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.severity} · {item.service} · {item.id.slice(-8)}
                </option>
              ))}
            </select>
            <Button
              size="sm"
              variant="primary"
              disabled={!incident || start.isPending}
              loading={start.isPending}
              onClick={() => start.mutate()}
            >
              {data ? "Re-run Deterministic Investigation" : "Investigate Incident"}
            </Button>
            {incident && onOpenIncident && (
              <Button size="sm" variant="secondary" onClick={() => onOpenIncident(incident)}>
                Incident Workspace
              </Button>
            )}
          </div>
        }
      />

      {start.isError && <ErrorState error={start.error} />}
      {records.isPending && Boolean(incident) && <SkeletonBlock rows={5} />}
      {!incident && (
        <EmptyState
          title="No incidents available"
          description="Launch a scenario from Scenario Lab to run correlation and causal attribution."
        />
      )}

      {data && (
        <div className="space-y-5">
          <Panel
            dense
            title="Attribution Decision"
            subtitle={data.decision?.review_question ?? "Does linked evidence establish the proposed mechanism?"}
            aside={
              <div className="flex items-center gap-2">
                <IdBadge id={data.id} keep={10} />
                <StatusPill status={data.status} />
                {data.trace_id && onOpenTrace && (
                  <Button size="sm" variant="ghost" onClick={() => onOpenTrace(data.trace_id!)}>
                    Trace ↗
                  </Button>
                )}
              </div>
            }
          >
            <div className="space-y-4 text-xs">
              <p className="text-ink-secondary">{data.decision?.reason}</p>
              {winningChange ? (
                <ConfigDiffViewer
                  origin="Historical Change"
                  resourceKind={winningChange.object.kind}
                  resourceName={winningChange.object.name}
                  namespace={winningChange.object.namespace}
                  source={winningChange.source}
                  revision={winningChange.locator}
                  provenance={winningChange.provenance}
                  fields={winningChange.fields}
                />
              ) : (
                <div className="rounded-md border border-amber-500/35 bg-amber-500/10 p-3 text-tone-warning">
                  Abstained — no unsupported change proposal generated.
                </div>
              )}

              {!!data.correlation?.gaps.length && (
                <div className="rounded-md border border-amber-500/35 bg-amber-500/10 p-3 text-tone-warning">
                  Explicit gaps: {data.correlation.gaps.join("; ")}
                </div>
              )}

              <ReviewForm data={data} refresh={() => void records.refetch()} />
            </div>
          </Panel>

          <Panel dense title={`Ranked Candidates (${data.decision?.candidates.length ?? 0})`}>
            <div className="grid gap-3 md:grid-cols-2">
              {(data.decision?.candidates ?? []).map((cand: Candidate) => (
                <div
                  key={cand.id}
                  className={`rounded-lg border p-3.5 text-xs space-y-2 ${
                    cand.id === data.decision?.proposal
                      ? "border-brand/40 bg-brand-soft/25"
                      : "border-border-subtle bg-surface-elevated"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-ink-primary">
                      {cand.target ?? "Unknown"} · {formatHumanLabel(cand.mechanism)}
                    </span>
                    <StatusPill status={cand.eligible ? "eligible" : "rejected"} tone={cand.eligible ? "success" : "danger"} />
                  </div>
                  <ul className="list-disc space-y-0.5 pl-4 text-ink-secondary">
                    {cand.reasons.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                    {cand.missing.map((m) => (
                      <li key={m} className="text-tone-warning">
                        Missing: {m}
                      </li>
                    ))}
                  </ul>
                  <div className="flex flex-wrap gap-1.5">
                    {cand.evidence.map((eid) => {
                      const sig = data.correlation?.signals.find((s) => s.id === eid);
                      return (
                        <button
                          key={eid}
                          type="button"
                          onClick={() => sig && setDrawerSignal(sig)}
                          className="rounded border border-border-subtle bg-surface px-1.5 py-0.5 font-mono text-[10px] text-brand hover:underline"
                        >
                          {eid}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </Panel>

          <Panel
            dense
            title="Correlated Signals & Review History"
            aside={
              <select
                aria-label="Filter signal kind"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                className="rounded border border-border-subtle bg-canvas px-2 py-1 text-xs text-ink-primary"
              >
                <option value="all">All signal kinds</option>
                <option value="metric">Metrics</option>
                <option value="log">Logs</option>
                <option value="trace">Traces</option>
              </select>
            }
          >
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap gap-1.5">
                {(data.correlation?.signals ?? [])
                  .filter((s) => filter === "all" || s.kind === filter)
                  .slice(0, 24)
                  .map((sig) => (
                    <button
                      key={sig.id}
                      type="button"
                      onClick={() => setDrawerSignal(sig)}
                      className="rounded border border-border-subtle bg-surface-elevated px-2.5 py-1 font-mono text-ink-secondary hover:border-brand/40 hover:text-ink-primary"
                    >
                      {sig.kind} · {sig.service} · {sig.id.slice(-8)}
                    </button>
                  ))}
              </div>
              {!!data.reviews?.length && (
                <div className="border-t border-border-subtle pt-3">
                  <h4 className="mb-1.5 font-semibold text-ink-primary">Recorded Reviews</h4>
                  {data.reviews.map((rev) => (
                    <div key={rev.version} className="text-ink-secondary">
                      v{rev.version} · <strong className="text-ink-primary">{rev.action}</strong> by {rev.actor} ({formatBst(rev.at)}) — {rev.rationale}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </Panel>
        </div>
      )}

      <Drawer
        open={Boolean(drawerSignal)}
        onClose={() => setDrawerSignal(null)}
        title={drawerSignal ? `Signal: ${drawerSignal.id}` : "Signal"}
        subtitle={drawerSignal ? `${drawerSignal.source} · ${drawerSignal.locator}` : undefined}
      >
        {drawerSignal && (
          <div className="space-y-3 text-xs">
            <ProvenanceBadge provenance={drawerSignal.provenance} />
            <pre className="overflow-x-auto rounded border border-border-subtle bg-canvas p-3 font-mono text-[11px] text-ink-primary">
              {JSON.stringify(drawerSignal.attributes, null, 2)}
            </pre>
          </div>
        )}
      </Drawer>
    </div>
  );
}
