import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { ConfigDiffViewer } from "../components/ui/ConfigDiffViewer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, PageHeader, ProvenanceBadge, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBst, formatHumanLabel } from "../lib/format";

export function Remediation({
  onOpenIncident,
  onOpenTrace,
}: {
  onOpenIncident?: (incidentId: string) => void;
  onOpenTrace?: (traceId: string) => void;
}) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const [proposal, setProposal] = useState("");
  const [id, setId] = useState("");
  const [rationale, setRationale] = useState("Operator reviewed Saga synchronization step.");

  const status = useQuery({ queryKey: ["remediation-status"], queryFn: api.remediationStatus });
  const proposals = useQuery({
    queryKey: ["safety-evaluations"],
    queryFn: api.safetyEvaluations,
    refetchInterval: 6000,
  });
  const sagas = useQuery({
    queryKey: ["remediation-sagas"],
    queryFn: api.remediationSagas,
    refetchInterval: 4500,
  });

  const activeId = id || sagas.data?.[0]?.id || "";
  const detail = useQuery({
    queryKey: ["remediation-saga", activeId],
    queryFn: () => api.remediationSaga(activeId),
    enabled: Boolean(activeId),
    refetchInterval: 4500,
  });

  const item = detail.data;
  const incidentId = item?.authorization.incident_id;
  const incident = useQuery({
    queryKey: ["remediation-incident", incidentId],
    queryFn: () => api.incident(incidentId!),
    enabled: Boolean(incidentId),
    refetchInterval: 4500,
  });

  const operation = useMutation({
    mutationFn: (action: "start" | "approve" | "reject" | "cancel" | "close") =>
      action === "start"
        ? api.remediationStart(proposal, token, true)
        : api.remediationReview(activeId, { version: item!.version, action, rationale }, token),
    onSuccess: (result, action) => {
      setId(result.id);
      void sagas.refetch();
      void detail.refetch();
      toast.push({ title: `Saga action "${action}" applied`, tone: "success" });
    },
  });

  const actions =
    item?.status === "waiting_for_review"
      ? (["approve", "reject"] as const)
      : item?.status === "verified"
        ? (["close"] as const)
        : item && ["waiting_for_ci", "waiting_for_sync", "blocked"].includes(item.status)
          ? (["cancel"] as const)
          : [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Remediation Command Center"
        subtitle="Authorized, idempotent, reversible execution Sagas. Simulated Git/PR/CI steps are explicitly labeled; real external production pull requests are never fabricated."
        actions={!token ? <OperatorTokenBar compact /> : undefined}
      />

      <Panel
        dense
        title="Simulator Control & Queue"
        aside={
          status.data && (
            <div className="flex items-center gap-2">
              <ProvenanceBadge provenance={status.data.provenance} />
              <StatusPill status={status.data.enabled ? "enabled" : "disabled"} />
            </div>
          )
        }
      >
        <div className="grid gap-3 md:grid-cols-2 text-xs">
          {status.data?.enabled ? (
            <div className="flex flex-wrap items-end gap-2">
              <label className="grid flex-1 gap-1 text-ink-secondary">
                Authorized Proposal
                <select
                  value={proposal}
                  onChange={(e) => setProposal(e.target.value)}
                  className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
                >
                  <option value="">Choose authorization…</option>
                  {(proposals.data ?? [])
                    .filter((entry) => Boolean(entry.decision.authorization))
                    .map((entry) => (
                      <option value={entry.id} key={entry.id}>
                        {entry.proposal.target.namespace}/{entry.proposal.target.name} · {entry.id.slice(-8)}
                      </option>
                    ))}
                </select>
              </label>
              <Button
                size="sm"
                variant="primary"
                disabled={!token || !proposal || operation.isPending}
                onClick={() => operation.mutate("start")}
              >
                Execute Authorization
              </Button>
            </div>
          ) : (
            <p className="text-ink-muted">Remediation simulator is disabled on this profile.</p>
          )}

          <label className="grid gap-1 text-ink-secondary">
            Select Saga ({sagas.data?.length ?? 0})
            <select
              value={activeId}
              onChange={(e) => setId(e.target.value)}
              className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
            >
              {(sagas.data ?? []).map((entry) => (
                <option key={entry.id} value={entry.id}>
                  {formatHumanLabel(entry.status)} · {entry.authorization.target.namespace}/
                  {entry.authorization.target.name} · {entry.id.slice(-8)}
                </option>
              ))}
            </select>
          </label>
        </div>
        {(operation.error || detail.error) && (
          <div className="mt-3">
            <ErrorState error={operation.error || detail.error} title="Remediation command error" />
          </div>
        )}
      </Panel>

      {sagas.isPending ? (
        <SkeletonBlock rows={5} />
      ) : !item ? (
        <EmptyState
          title="No remediation Sagas executed"
          description="Execute Scenario A or H from Scenario Lab to observe the complete authorization -> simulated PR -> CI -> conditional sync lifecycle."
        />
      ) : (
        <Panel
          dense
          title={`${item.authorization.target.kind}/${item.authorization.target.namespace}/${item.authorization.target.name}`}
          subtitle={item.reason ? `Reason: ${formatHumanLabel(item.reason)}` : undefined}
          aside={
            <div className="flex flex-wrap items-center gap-2">
              <IdBadge id={item.id} keep={10} />
              <ProvenanceBadge provenance={item.provenance} />
              <StatusPill status={item.status} />
              {item.trace_id && onOpenTrace && (
                <Button size="sm" variant="ghost" onClick={() => onOpenTrace(item.trace_id!)}>
                  Trace ↗
                </Button>
              )}
            </div>
          }
        >
          <div className="space-y-4 text-xs">
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                <div className="text-ink-muted">Simulated PR / CI / Sync</div>
                <div className="mt-0.5 font-mono font-semibold text-ink-primary">
                  {item.pull_request.status} / {item.ci ?? "pending"} / {item.sync ?? "pending"}
                </div>
              </div>
              <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                <div className="text-ink-muted">Base Revision</div>
                <div className="mt-0.5 truncate font-mono text-ink-primary" title={item.authorization.revision}>
                  {item.authorization.revision}
                </div>
              </div>
              <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                <div className="text-ink-muted">Desired Revision</div>
                <div className="mt-0.5 truncate font-mono text-ink-primary">
                  {item.desired_revision ?? "Pending"}
                </div>
              </div>
              <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                <div className="text-ink-muted">Applied Revision</div>
                <div className="mt-0.5 truncate font-mono text-ink-primary">
                  {item.applied_revision ?? "Pending"}
                </div>
              </div>
            </div>

            <ConfigDiffViewer
              origin="Applied Configuration"
              resourceKind={item.authorization.target.kind}
              resourceName={item.authorization.target.name}
              namespace={item.authorization.target.namespace}
              revision={item.applied_revision ?? item.desired_revision ?? item.authorization.revision}
              provenance={item.provenance}
              fields={item.authorization.fields.map((f) => ({ ...f, operation: "restore" }))}
            />

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-ink-secondary">
                <span>Incident:</span>
                <IdBadge
                  id={item.authorization.incident_id}
                  keep={10}
                  onClick={onOpenIncident ? () => onOpenIncident(item.authorization.incident_id) : undefined}
                />
                {incident.data?.status && <StatusPill status={incident.data.status} />}
              </div>

              {actions.length > 0 && (
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    aria-label="Decision rationale"
                    placeholder="Decision rationale…"
                    className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
                    value={rationale}
                    onChange={(e) => setRationale(e.target.value)}
                    maxLength={500}
                  />
                  {actions.map((action) => (
                    <Button
                      key={action}
                      size="sm"
                      variant={action === "approve" || action === "close" ? "primary" : "danger"}
                      disabled={!token || rationale.trim().length < 8 || operation.isPending}
                      onClick={() => operation.mutate(action)}
                    >
                      {formatHumanLabel(action)}
                    </Button>
                  ))}
                </div>
              )}
            </div>

            {!!item.events?.length && (
              <div className="border-t border-border-subtle pt-3">
                <h3 className="mb-2 font-semibold text-ink-primary">Saga Step History</h3>
                <div className="space-y-1.5">
                  {item.events.map((ev) => (
                    <div
                      key={ev.version}
                      className="flex flex-wrap items-center justify-between gap-2 rounded border border-border-subtle bg-surface-elevated px-3 py-1.5 font-mono text-[11px]"
                    >
                      <span className="text-ink-primary">
                        v{ev.version} · {formatHumanLabel(ev.kind)} → {formatHumanLabel(ev.details.status)}
                        {ev.details.reason ? ` (${ev.details.reason})` : ""}
                      </span>
                      <div className="flex items-center gap-2">
                        {ev.details.trace_id && onOpenTrace && (
                          <button
                            type="button"
                            onClick={() => onOpenTrace(ev.details.trace_id!)}
                            className="text-brand hover:underline"
                          >
                            Trace ↗
                          </button>
                        )}
                        <span className="text-ink-muted">{formatBst(ev.at)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </Panel>
      )}
    </div>
  );
}
