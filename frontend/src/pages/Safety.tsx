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

export function Safety({
  onOpenIncident,
  onOpenRemediation,
}: {
  onOpenIncident?: (incidentId: string) => void;
  onOpenRemediation?: () => void;
}) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const [incident, setIncident] = useState("");
  const [identity, setIdentity] = useState("");
  const [rationale, setRationale] = useState("");

  const policy = useQuery({ queryKey: ["safety-policy"], queryFn: api.safetyPolicies });
  const records = useQuery({
    queryKey: ["safety-evaluations"],
    queryFn: api.safetyEvaluations,
    refetchInterval: 6000,
  });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents });

  const selectedId = identity || records.data?.[0]?.id || "";
  const item = records.data?.find((r) => r.id === selectedId);
  const history = useQuery({
    queryKey: ["safety-history", selectedId],
    queryFn: () => api.safetyHistory(selectedId),
    enabled: Boolean(selectedId),
    refetchInterval: 6000,
  });

  const work = useMutation({
    mutationFn: (action: "propose" | "evaluate" | "approve" | "reject" | "revoke") => {
      if (action === "propose") return api.safetyProposal(incident, token);
      if (action === "evaluate") return api.safetyEvaluate(selectedId, token);
      return api.safetyApproval(selectedId, { version: item!.version, action, rationale }, token);
    },
    onSuccess: (res, action) => {
      if (action === "propose" && res?.id) setIdentity(res.id);
      void records.refetch();
      void history.refetch();
      toast.push({ title: `Safety action "${action}" completed`, tone: "success" });
    },
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title="Safety Authority & Governance"
        subtitle="Deterministic 13-guard chain outside the AI model. AI proposals never confer execution authority without policy, target revision, and human approval."
        actions={!token ? <OperatorTokenBar compact /> : undefined}
      />

      {/* Policy Mandatory Order */}
      {policy.data && (
        <Panel
          dense
          title={`Active Safety Policy (${policy.data.version})`}
          subtitle={`Action allowlist: ${policy.data.action} · Mandatory operator approval: ${String(policy.data.approval_required)}`}
        >
          <div className="flex flex-wrap gap-2 text-xs">
            {policy.data.mandatory_order.map((g, idx) => (
              <span
                key={g}
                className="inline-flex items-center gap-1.5 rounded-md border border-border-subtle bg-surface-elevated px-2.5 py-1 font-mono text-ink-primary"
              >
                <span className="text-ink-muted">{idx + 1}.</span>
                {g}
              </span>
            ))}
          </div>
        </Panel>
      )}

      {/* Proposal & Selector Controls */}
      <Panel dense title="Evaluate or Select Safety Proposal">
        <div className="grid gap-3 md:grid-cols-2 text-xs">
          <div className="flex flex-wrap items-end gap-2">
            <label className="grid flex-1 gap-1 text-ink-secondary">
              Attributed Incident
              <select
                value={incident}
                onChange={(e) => setIncident(e.target.value)}
                className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
              >
                <option value="">Choose incident…</option>
                {(incidents.data ?? []).map((entry) => (
                  <option key={entry.id} value={entry.id}>
                    {entry.service} · {entry.status} · {entry.id.slice(-8)}
                  </option>
                ))}
              </select>
            </label>
            <Button
              size="sm"
              variant="primary"
              disabled={!token || !incident || work.isPending}
              loading={work.isPending}
              onClick={() => work.mutate("propose")}
            >
              Evaluate Proposal
            </Button>
          </div>

          <label className="grid gap-1 text-ink-secondary">
            Recorded Evaluation ({records.data?.length ?? 0})
            <select
              value={selectedId}
              onChange={(e) => setIdentity(e.target.value)}
              className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
            >
              {(records.data ?? []).map((record) => (
                <option key={record.id} value={record.id}>
                  {record.proposal.target.namespace}/{record.proposal.target.name} ·{" "}
                  {record.decision.status} · {record.id.slice(-8)}
                </option>
              ))}
            </select>
          </label>
        </div>
        {(work.error || records.error) && (
          <div className="mt-3">
            <ErrorState error={work.error || records.error} title="Safety evaluation error" />
          </div>
        )}
      </Panel>

      {/* Evaluation Detail */}
      {records.isPending ? (
        <SkeletonBlock rows={5} />
      ) : !item ? (
        <EmptyState
          title="No safety evaluations recorded"
          description="Confirm an incident attribution first or run Scenario A, F, or G in Scenario Lab."
        />
      ) : (
        <div className="space-y-5">
          <Panel
            dense
            title={`${item.proposal.target.kind}/${item.proposal.target.namespace}/${item.proposal.target.name}`}
            subtitle={`Policy ${item.decision.policy_version} · Risk: ${item.decision.risk ?? "unknown"}`}
            aside={
              <div className="flex items-center gap-2">
                <IdBadge id={item.id} keep={10} />
                <ProvenanceBadge provenance={item.proposal.provenance} />
                <StatusPill status={item.decision.status} />
              </div>
            }
          >
            <div className="space-y-4 text-xs">
              <div className="grid gap-2.5 sm:grid-cols-3">
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">Action Digest (SHA-256)</div>
                  <div className="mt-0.5 truncate font-mono text-ink-primary" title={item.proposal.digest}>
                    {item.proposal.digest}
                  </div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">Target Revision</div>
                  <div className="mt-0.5 truncate font-mono text-ink-primary">
                    {item.proposal.revision ?? "Unavailable"}
                  </div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">Incident Reference</div>
                  <div className="mt-0.5">
                    <IdBadge
                      id={item.proposal.incident_id}
                      keep={10}
                      onClick={onOpenIncident ? () => onOpenIncident(item.proposal.incident_id) : undefined}
                    />
                  </div>
                </div>
              </div>

              <ConfigDiffViewer
                origin={item.decision.status === "authorized" ? "Authorized Remediation" : "Proposed Remediation"}
                resourceKind={item.proposal.target.kind}
                resourceName={item.proposal.target.name}
                namespace={item.proposal.target.namespace}
                revision={item.proposal.revision}
                provenance={item.proposal.provenance}
                fields={item.proposal.fields.map((f) => ({ ...f, operation: "restore" }))}
              />

              {/* Ordered Guard Inspector */}
              <div>
                <h3 className="mb-2 font-semibold text-ink-primary">
                  Ordered Guard Inspector ({item.decision.guards.length} checks)
                </h3>
                <div className="grid gap-2 md:grid-cols-2 lg:grid-cols-3">
                  {item.decision.guards.map((guard, idx) => (
                    <div
                      key={guard.id}
                      className="rounded-md border border-border-subtle bg-surface-elevated p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono font-semibold text-ink-primary">
                          {idx + 1}. {formatHumanLabel(guard.id)}
                        </span>
                        <StatusPill status={guard.outcome} />
                      </div>
                      <p className="mt-1 text-[11px] text-ink-secondary">{guard.reason}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Approval Controls */}
              {item.approval && (
                <div className="rounded-lg border border-border-subtle bg-surface-elevated p-3.5 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-semibold text-ink-primary">
                      Operator Approval: <StatusPill status={item.approval.status} />
                    </div>
                    <span className="font-mono text-[11px] text-ink-muted">
                      Expires {formatBst(item.approval.expires_at)}
                    </span>
                  </div>
                  {item.approval.rationale && (
                    <p className="text-ink-secondary">
                      {item.approval.actor}: {item.approval.rationale}
                    </p>
                  )}
                  <input
                    aria-label="Approval rationale"
                    placeholder="Approval rationale (min 8 chars)…"
                    maxLength={500}
                    value={rationale}
                    onChange={(e) => setRationale(e.target.value)}
                    className="w-full rounded-md border border-border-subtle bg-canvas px-3 py-1.5 text-xs text-ink-primary"
                  />
                  <div className="flex flex-wrap gap-2">
                    {(["approve", "reject", "revoke"] as const).map((action) => (
                      <Button
                        key={action}
                        size="sm"
                        variant={action === "approve" ? "primary" : action === "reject" ? "danger" : "secondary"}
                        disabled={
                          !token ||
                          rationale.trim().length < 8 ||
                          work.isPending ||
                          (action === "revoke"
                            ? !["pending", "approved"].includes(item.approval!.status)
                            : item.approval!.status !== "pending")
                        }
                        onClick={() => work.mutate(action)}
                      >
                        {formatHumanLabel(action)}
                      </Button>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!token || work.isPending}
                  onClick={() => work.mutate("evaluate")}
                >
                  Revalidate Current State
                </Button>
                {item.decision.authorization && onOpenRemediation && (
                  <Button size="sm" variant="primary" onClick={onOpenRemediation}>
                    Proceed to Remediation →
                  </Button>
                )}
              </div>

              {!!history.data?.history.length && (
                <div className="border-t border-border-subtle pt-3">
                  <h4 className="mb-1.5 font-semibold text-ink-primary">Decision History</h4>
                  <ul className="space-y-1 font-mono text-[11px] text-ink-secondary">
                    {history.data.history.map((ev) => (
                      <li key={ev.version}>
                        {formatBst(ev.at)} · {formatHumanLabel(ev.type)} · {formatHumanLabel(ev.status)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </Panel>
        </div>
      )}
    </div>
  );
}
