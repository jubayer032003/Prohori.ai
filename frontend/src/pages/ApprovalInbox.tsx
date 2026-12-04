import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckSquare } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { formatBst } from "../lib/format";

type FilterKind = "all" | "safety" | "agent" | "saga_pr" | "closure";

export function ApprovalInbox({ onOpenIncident }: { onOpenIncident: (incidentId: string) => void }) {
  const { token } = useOperatorAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<FilterKind>("all");
  const [rationale, setRationale] = useState("Verified supporting evidence and authorization scope.");

  const safetyList = useQuery({
    queryKey: ["safety-evaluations"],
    queryFn: api.safetyEvaluations,
    refetchInterval: 6000,
  });
  const sessions = useQuery({
    queryKey: ["agent-sessions"],
    queryFn: api.agentSessions,
    refetchInterval: 6000,
  });
  const sagas = useQuery({
    queryKey: ["remediation-sagas"],
    queryFn: api.remediationSagas,
    refetchInterval: 6000,
  });

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["safety-evaluations"] });
    void queryClient.invalidateQueries({ queryKey: ["agent-sessions"] });
    void queryClient.invalidateQueries({ queryKey: ["remediation-sagas"] });
    void queryClient.invalidateQueries({ queryKey: ["incidents"] });
  };

  const actSafety = useMutation({
    mutationFn: ({ id, version, action }: { id: string; version: number; action: "approve" | "reject" }) =>
      api.safetyApproval(id, { version, action, rationale }, token),
    onSuccess: (_, vars) => {
      toast.push({ title: `Safety proposal ${vars.action}d`, tone: vars.action === "approve" ? "success" : "info" });
      invalidateAll();
    },
  });

  const actAgent = useMutation({
    mutationFn: ({
      checkpointId,
      sessionId,
      version,
      action,
    }: {
      checkpointId: string;
      sessionId: string;
      version: number;
      action: "approve" | "reject";
    }) => api.agentReview(checkpointId, { session_id: sessionId, version, action, rationale }, token),
    onSuccess: (_, vars) => {
      toast.push({ title: `Agent checkpoint ${vars.action}d`, tone: "success" });
      invalidateAll();
    },
  });

  const actSaga = useMutation({
    mutationFn: ({
      sagaId,
      version,
      action,
    }: {
      sagaId: string;
      version: number;
      action: "approve" | "reject" | "close";
    }) => api.remediationReview(sagaId, { version, action, rationale }, token),
    onSuccess: (_, vars) => {
      toast.push({ title: `Saga ${vars.action} applied`, tone: "success" });
      invalidateAll();
    },
  });

  const pendingSafety = useMemo(
    () => (safetyList.data ?? []).filter((e) => e.approval?.status === "pending"),
    [safetyList.data],
  );
  const pendingCheckpoints = useMemo(
    () => (sessions.data ?? []).filter((s) => s.checkpoint?.status === "pending"),
    [sessions.data],
  );
  const pendingPrs = useMemo(
    () => (sagas.data ?? []).filter((s) => s.status === "waiting_for_review"),
    [sagas.data],
  );
  const pendingClosures = useMemo(
    () => (sagas.data ?? []).filter((s) => s.status === "verified"),
    [sagas.data],
  );

  const totalPending =
    pendingSafety.length + pendingCheckpoints.length + pendingPrs.length + pendingClosures.length;
  const anyError = actSafety.error || actAgent.error || actSaga.error;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Approval Inbox"
        subtitle="Centralized queue of human governance decisions. Nothing is auto-approved; every mutation requires operator token authentication and rationale."
        actions={!token ? <OperatorTokenBar compact /> : undefined}
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Safety Authorizations" value={pendingSafety.length} tone={pendingSafety.length ? "warning" : "neutral"} onClick={() => setFilter("safety")} />
        <MetricCard label="Agent Checkpoints" value={pendingCheckpoints.length} tone={pendingCheckpoints.length ? "warning" : "neutral"} onClick={() => setFilter("agent")} />
        <MetricCard label="Simulated PR Reviews" value={pendingPrs.length} tone={pendingPrs.length ? "info" : "neutral"} onClick={() => setFilter("saga_pr")} />
        <MetricCard label="Eligible Closures" value={pendingClosures.length} tone={pendingClosures.length ? "success" : "neutral"} onClick={() => setFilter("closure")} />
      </div>

      {/* Filter & Rationale Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border-subtle bg-surface p-3.5 text-xs">
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["all", `All (${totalPending})`],
              ["safety", `Remediation Auth (${pendingSafety.length})`],
              ["agent", `Agent Checkpoints (${pendingCheckpoints.length})`],
              ["saga_pr", `PR Reviews (${pendingPrs.length})`],
              ["closure", `Closures (${pendingClosures.length})`],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setFilter(key)}
              className={`rounded border px-2.5 py-1 transition ${
                filter === key
                  ? "border-brand/40 bg-brand-soft font-medium text-brand"
                  : "border-border-subtle bg-surface-elevated text-ink-secondary hover:text-ink-primary"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <label className="flex flex-1 min-w-[260px] items-center gap-2 text-ink-secondary">
          <span className="shrink-0 font-medium text-ink-primary">Rationale:</span>
          <input
            type="text"
            value={rationale}
            onChange={(e) => setRationale(e.target.value)}
            maxLength={500}
            className="w-full rounded border border-border-subtle bg-canvas px-2.5 py-1 text-xs text-ink-primary"
          />
        </label>
      </div>

      {anyError && <ErrorState error={anyError} title="Approval action failed" />}

      {safetyList.isPending && sessions.isPending && sagas.isPending ? (
        <SkeletonBlock rows={4} />
      ) : totalPending === 0 ? (
        <Panel dense title="Queue Status">
          <EmptyState
            title="Approval inbox is empty"
            description="Launch Scenario A or H in Scenario Lab to generate live authorization, review, and closure decisions."
          />
        </Panel>
      ) : (
        <div className="space-y-3">
          {(filter === "all" || filter === "safety") &&
            pendingSafety.map((sf) => (
              <div
                key={sf.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border-subtle bg-surface p-4 text-xs"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusPill status="needs_review" />
                    <span className="font-semibold text-ink-primary">
                      Remediation Authorization · {sf.proposal.target.kind}/{sf.proposal.target.namespace}/{sf.proposal.target.name}
                    </span>
                    <IdBadge id={sf.id} keep={10} />
                  </div>
                  <div className="text-ink-secondary">
                    Incident: <IdBadge id={sf.proposal.incident_id} keep={8} onClick={() => onOpenIncident(sf.proposal.incident_id)} />{" "}
                    · Expires: {formatBst(sf.approval?.expires_at)} · Digest: <span className="font-mono">{sf.proposal.digest.slice(0, 12)}</span>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={!token || rationale.trim().length < 8 || actSafety.isPending}
                    onClick={() => actSafety.mutate({ id: sf.id, version: sf.version, action: "approve" })}
                  >
                    Approve Authorization
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    disabled={!token || rationale.trim().length < 8 || actSafety.isPending}
                    onClick={() => actSafety.mutate({ id: sf.id, version: sf.version, action: "reject" })}
                  >
                    Reject
                  </Button>
                </div>
              </div>
            ))}

          {(filter === "all" || filter === "agent") &&
            pendingCheckpoints.map((sess) => (
              <div
                key={sess.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border-subtle bg-surface p-4 text-xs"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusPill status="waiting_for_review" />
                    <span className="font-semibold text-ink-primary">
                      Agent Checkpoint · {sess.checkpoint?.proposal.kind}
                    </span>
                    <IdBadge id={sess.id} keep={10} />
                  </div>
                  <div className="text-ink-secondary">
                    Incident: <IdBadge id={sess.incident_id} keep={8} onClick={() => onOpenIncident(sess.incident_id)} />{" "}
                    · {sess.checkpoint?.proposal.question ?? "Review proposed action"} · Expires {formatBst(sess.checkpoint?.expires_at)}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={!token || rationale.trim().length < 8 || actAgent.isPending}
                    onClick={() =>
                      actAgent.mutate({
                        checkpointId: sess.checkpoint!.id,
                        sessionId: sess.id,
                        version: sess.version,
                        action: "approve",
                      })
                    }
                  >
                    Approve Checkpoint
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    disabled={!token || rationale.trim().length < 8 || actAgent.isPending}
                    onClick={() =>
                      actAgent.mutate({
                        checkpointId: sess.checkpoint!.id,
                        sessionId: sess.id,
                        version: sess.version,
                        action: "reject",
                      })
                    }
                  >
                    Reject
                  </Button>
                </div>
              </div>
            ))}

          {(filter === "all" || filter === "saga_pr") &&
            pendingPrs.map((sg) => (
              <div
                key={sg.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border-subtle bg-surface p-4 text-xs"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusPill status={sg.status} />
                    <span className="font-semibold text-ink-primary">
                      Simulated PR Review · {sg.authorization.target.namespace}/{sg.authorization.target.name}
                    </span>
                    <IdBadge id={sg.id} keep={10} />
                  </div>
                  <div className="text-ink-secondary">
                    Incident: <IdBadge id={sg.authorization.incident_id} keep={8} onClick={() => onOpenIncident(sg.authorization.incident_id)} />{" "}
                    · CI: {sg.ci ?? "pending"}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={!token || rationale.trim().length < 8 || actSaga.isPending}
                    onClick={() => actSaga.mutate({ sagaId: sg.id, version: sg.version, action: "approve" })}
                  >
                    Approve PR &amp; Sync
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    disabled={!token || rationale.trim().length < 8 || actSaga.isPending}
                    onClick={() => actSaga.mutate({ sagaId: sg.id, version: sg.version, action: "reject" })}
                  >
                    Reject
                  </Button>
                </div>
              </div>
            ))}

          {(filter === "all" || filter === "closure") &&
            pendingClosures.map((sg) => (
              <div
                key={sg.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-emerald-500/35 bg-surface p-4 text-xs"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusPill status={sg.status} />
                    <span className="inline-flex items-center gap-1 font-semibold text-ink-primary">
                      <CheckSquare className="size-3.5 text-tone-success" />
                      Eligible Incident Closure · {sg.authorization.target.name}
                    </span>
                    <IdBadge id={sg.id} keep={10} />
                  </div>
                  <div className="text-ink-secondary">
                    Incident: <IdBadge id={sg.authorization.incident_id} keep={8} onClick={() => onOpenIncident(sg.authorization.incident_id)} />{" "}
                    · 300s recovery hold verified cleanly
                  </div>
                </div>
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!token || rationale.trim().length < 8 || actSaga.isPending}
                  onClick={() => actSaga.mutate({ sagaId: sg.id, version: sg.version, action: "close" })}
                >
                  Close Verified Incident
                </Button>
              </div>
            ))}
        </div>
      )}
    </div>
  );
}
