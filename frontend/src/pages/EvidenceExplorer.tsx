import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Copy, ExternalLink, FileSearch } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { ConfigDiffViewer } from "../components/ui/ConfigDiffViewer";
import { Drawer } from "../components/ui/Drawer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, PageHeader, ProvenanceBadge, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { formatBst, formatBstShort } from "../lib/format";

type SignalTab = "metrics" | "logs" | "traces" | "changes";

export function EvidenceExplorer({
  initialServiceId,
  onOpenTrace,
}: {
  initialServiceId?: string;
  onOpenTrace: (traceId: string) => void;
}) {
  const toast = useToast();
  const [tab, setTab] = useState<SignalTab>("metrics");
  const [serviceId, setServiceId] = useState(initialServiceId || "gateway-edge");
  useEffect(() => {
    if (initialServiceId) setServiceId(initialServiceId);
  }, [initialServiceId]);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [selectedIncidentId, setSelectedIncidentId] = useState("");

  const services = useQuery({ queryKey: ["services"], queryFn: api.services });
  const telemetry = useQuery({
    queryKey: ["telemetry-explorer", tab, serviceId],
    queryFn: () => api.telemetry(tab === "changes" ? "logs" : tab, serviceId),
    enabled: tab !== "changes",
  });
  const storedEvidence = useQuery({
    queryKey: ["stored-evidence-list"],
    queryFn: () => api.evidenceList({ limit: 50 }),
    refetchInterval: 15000,
  });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents });
  const activeIncId = selectedIncidentId || incidents.data?.[0]?.id || "";
  const investigations = useQuery({
    queryKey: ["evidence-explorer-inv", activeIncId],
    queryFn: () => api.investigations(activeIncId),
    enabled: tab === "changes" && Boolean(activeIncId),
  });
  const evidenceDetail = useQuery({
    queryKey: ["evidence-detail", selectedEvidenceId],
    queryFn: () => api.evidenceDetail(selectedEvidenceId!),
    enabled: Boolean(selectedEvidenceId),
  });

  const copyReference = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast.push({ title: "Copied query/reference", detail: text, tone: "info" });
    } catch {
      // Ignore clipboard failures.
    }
  };

  const items = (telemetry.data?.items ?? []) as Array<Record<string, unknown>>;
  const inv = investigations.data?.[0];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Evidence Explorer"
        subtitle="Query Metrics, Logs, Traces, and Change Intelligence sources with explicit gaps, untrusted-data escaping, and native locator references."
        actions={
          <label className="flex items-center gap-2 text-xs text-ink-secondary">
            <span>Service:</span>
            <select
              aria-label="Evidence service"
              value={serviceId}
              onChange={(e) => setServiceId(e.target.value)}
              className="rounded-md border border-border-subtle bg-surface px-2.5 py-1.5 text-xs text-ink-primary"
            >
              {(services.data ?? []).map((svc) => (
                <option key={svc.id} value={svc.id}>
                  {svc.application_id ? `[App] ${svc.name} — ${svc.id}` : svc.id}
                </option>
              ))}
            </select>
          </label>
        }
      />

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-border-subtle pb-3" role="tablist">
        {(
          [
            ["metrics", "Metrics (Prometheus)"],
            ["logs", "Logs (Loki)"],
            ["traces", "Traces (Tempo)"],
            ["changes", "Changes (4 Sources)"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={`rounded-md border px-3 py-1.5 text-xs font-medium transition ${
              tab === key
                ? "border-brand/40 bg-brand-soft text-brand"
                : "border-border-subtle bg-surface text-ink-secondary hover:text-ink-primary"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Telemetry Views */}
      {tab !== "changes" && (
        <Panel
          dense
          title={`${tab.toUpperCase()} Query Results — ${serviceId}`}
          subtitle={
            telemetry.data
              ? `Source: ${telemetry.data.source}${telemetry.data.retrieved_at ? ` · Retrieved ${formatBstShort(telemetry.data.retrieved_at)}` : ""}`
              : undefined
          }
          aside={
            telemetry.data?.query && (
              <Button
                size="sm"
                variant="secondary"
                icon={<Copy className="size-3" />}
                onClick={() => copyReference(telemetry.data!.query!)}
              >
                Copy Query
              </Button>
            )
          }
        >
          {telemetry.isPending ? (
            <SkeletonBlock rows={5} />
          ) : telemetry.isError ? (
            <ErrorState error={telemetry.error} onRetry={() => void telemetry.refetch()} />
          ) : (
            <div className="space-y-3 text-xs">
              {telemetry.data?.provenance && <ProvenanceBadge provenance={telemetry.data.provenance} />}
              {telemetry.data?.gaps.length ? (
                <div className="rounded-md border border-amber-500/35 bg-amber-500/10 p-3 text-tone-warning">
                  {telemetry.data.gaps.map((g, i) => (
                    <div key={i}>
                      <strong>{g.source}:</strong> {g.reason} ({g.retryable ? "retryable" : "terminal"})
                    </div>
                  ))}
                </div>
              ) : null}

              {items.length === 0 ? (
                <EmptyState
                  title={`No ${tab} records returned in the last 15 minutes`}
                  description="Empty results are distinct from unavailable backends. Run a scenario in Scenario Lab to populate live signals."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left font-mono text-[11px]">
                    <thead>
                      <tr className="border-b border-border-subtle uppercase text-ink-muted">
                        <th className="py-2 pr-3">Timestamp / Trace</th>
                        <th className="py-2 pr-3">Summary</th>
                        <th className="py-2 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-subtle">
                      {items.slice(0, 30).map((row, idx) => {
                        const traceId = typeof row.trace_id === "string" ? row.trace_id : null;
                        return (
                          <tr key={idx} className="hover:bg-surface-elevated">
                            <td className="py-2 pr-3 text-ink-secondary">
                              {traceId ? traceId.slice(0, 16) : `#${idx + 1}`}
                            </td>
                            <td className="max-w-2xl truncate py-2 pr-3 text-ink-primary">
                              {JSON.stringify(row)}
                            </td>
                            <td className="py-2 text-right">
                              {traceId && /^[0-9a-f]{32}$/.test(traceId) && (
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  icon={<ExternalLink className="size-3" />}
                                  onClick={() => onOpenTrace(traceId)}
                                >
                                  Waterfall
                                </Button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </Panel>
      )}

      {/* Changes View */}
      {tab === "changes" && (
        <Panel
          dense
          title="Four-Source Change Intelligence"
          subtitle="Git commits, GitOps controllers, Kubernetes audits, and feature flags scoped to an investigation."
          aside={
            <select
              aria-label="Investigation incident"
              value={activeIncId}
              onChange={(e) => setSelectedIncidentId(e.target.value)}
              className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1 text-xs text-ink-primary"
            >
              {(incidents.data ?? []).map((inc) => (
                <option key={inc.id} value={inc.id}>
                  {inc.service} · {inc.severity} · {inc.id.slice(-8)}
                </option>
              ))}
            </select>
          }
        >
          {!inv ? (
            <EmptyState
              title="No investigation selected"
              description="Choose an incident with an attribution investigation to inspect four-source change records."
            />
          ) : (
            <div className="space-y-4 text-xs">
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                {(inv.correlation?.coverage ?? []).map((cov) => (
                  <div key={cov.source} className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-medium text-ink-primary">{cov.source}</span>
                      <StatusPill status={cov.status} />
                    </div>
                    <div className="mt-1 text-[11px] text-ink-muted">{cov.count} entries</div>
                  </div>
                ))}
              </div>
              {(inv.correlation?.changes ?? []).map((chg) => (
                <ConfigDiffViewer
                  key={chg.id}
                  origin="Historical Change"
                  resourceKind={chg.object.kind}
                  resourceName={chg.object.name}
                  namespace={chg.object.namespace}
                  source={chg.source}
                  revision={chg.locator}
                  provenance={chg.provenance}
                  fields={chg.fields}
                />
              ))}
            </div>
          )}
        </Panel>
      )}

      {/* Persisted Canonical Evidence Store */}
      <Panel
        dense
        title="Canonical Stored Evidence Registry"
        subtitle="Click any record to inspect full raw locator, source, provenance, and safe escaped payload."
      >
        {storedEvidence.isPending ? (
          <SkeletonBlock rows={4} />
        ) : (storedEvidence.data?.items ?? []).length === 0 ? (
          <EmptyState title="No canonical evidence persisted yet" description="Run a replay in Scenario Lab." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border-subtle text-[11px] uppercase text-ink-muted">
                  <th className="py-2 pr-3">ID</th>
                  <th className="py-2 pr-3">Type</th>
                  <th className="py-2 pr-3">Source</th>
                  <th className="py-2 pr-3">Locator</th>
                  <th className="py-2 pr-3">Provenance</th>
                  <th className="py-2 pr-3">Occurred (BST)</th>
                  <th className="py-2 text-right">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {storedEvidence.data!.items.slice(0, 20).map((ev) => (
                  <tr key={ev.id} className="hover:bg-surface-elevated">
                    <td className="py-2 pr-3">
                      <IdBadge id={ev.id} keep={10} onClick={() => setSelectedEvidenceId(ev.id)} />
                    </td>
                    <td className="py-2 pr-3"><StatusPill status={ev.type} tone="info" /></td>
                    <td className="py-2 pr-3 font-mono text-ink-secondary">{ev.source}</td>
                    <td className="py-2 pr-3 font-mono text-[11px] text-ink-secondary">{ev.locator}</td>
                    <td className="py-2 pr-3"><ProvenanceBadge provenance={ev.provenance} /></td>
                    <td className="py-2 pr-3 font-mono text-[11px] text-ink-secondary">{formatBstShort(ev.occurred_at)}</td>
                    <td className="py-2 text-right">
                      <Button size="sm" variant="ghost" icon={<FileSearch className="size-3.5" />} onClick={() => setSelectedEvidenceId(ev.id)}>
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

      <Drawer
        open={Boolean(selectedEvidenceId)}
        onClose={() => setSelectedEvidenceId(null)}
        title={selectedEvidenceId ? `Evidence ${selectedEvidenceId}` : "Evidence"}
        subtitle={evidenceDetail.data ? `${evidenceDetail.data.source} · ${evidenceDetail.data.locator}` : undefined}
      >
        {evidenceDetail.isPending ? (
          <SkeletonBlock rows={3} />
        ) : evidenceDetail.data ? (
          <div className="space-y-3 text-xs">
            <div className="text-ink-secondary">Occurred: {formatBst(evidenceDetail.data.occurred_at)}</div>
            <pre className="overflow-x-auto rounded-lg border border-border-subtle bg-canvas p-3 font-mono text-[11px] text-ink-primary">
              {JSON.stringify(evidenceDetail.data.payload, null, 2)}
            </pre>
          </div>
        ) : null}
      </Drawer>
    </div>
  );
}
