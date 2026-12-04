import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { useOperatorAuth } from "../context/operatorAuthContext";

const field = "rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm";
const button = "rounded border border-emerald-700 px-3 py-2 text-sm text-emerald-200 disabled:opacity-40";
const label = (text: string) => text.replaceAll("_", " ");
const time = (text: string) => new Date(text).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

export function Remediation() {
  const { token: sessionToken } = useOperatorAuth();
  const [localToken, setLocalToken] = useState("");
  const token = localToken || sessionToken;
  const setToken = setLocalToken;
  const [proposal, setProposal] = useState("");
  const [id, setId] = useState("");
  const [rationale, setRationale] = useState("");
  const status = useQuery({ queryKey: ["remediation-status"], queryFn: api.remediationStatus });
  const proposals = useQuery({ queryKey: ["safety-evaluations"], queryFn: api.safetyEvaluations, refetchInterval: 5000 });
  const sagas = useQuery({ queryKey: ["remediation-sagas"], queryFn: api.remediationSagas, refetchInterval: 3500 });
  const detail = useQuery({ queryKey: ["remediation-saga", id], queryFn: () => api.remediationSaga(id), enabled: !!id, refetchInterval: 3500 });
  const item = detail.data;
  const incidentId = item?.authorization.incident_id;
  const incident = useQuery({
    queryKey: ["remediation-incident", incidentId],
    queryFn: () => api.incident(incidentId!),
    enabled: !!incidentId,
    refetchInterval: 3500,
  });
  const operation = useMutation({ mutationFn: (action: "start" | "approve" | "reject" | "cancel" | "close") => action === "start"
    ? api.remediationStart(proposal, token) : api.remediationReview(id, { version: item!.version, action, rationale }, token),
    onSuccess: (result) => { setId(result.id); void sagas.refetch(); if (result.id === id) void detail.refetch(); } });
  const actions = item?.status === "waiting_for_review" ? ["approve", "reject"] as const
    : item?.status === "verified" ? ["close"] as const
    : item && ["waiting_for_ci", "waiting_for_sync", "blocked"].includes(item.status) ? ["cancel"] as const : [];
  return <section id="remediation" className="mt-10 scroll-mt-8"><Panel title="Remediation">
    <div className="space-y-4 text-sm">
      <p>{status.data?.enabled ? "Development simulator enabled" : "Development simulator unavailable"}</p>
      {status.data?.enabled && <div className="flex flex-wrap items-end gap-2">
        <label className="text-xs text-slate-400">Demo operator token<input className={`mt-1 block ${field}`} type="password" value={token} onChange={(event) => setToken(event.target.value)} /></label>
        <label className="text-xs text-slate-400">Safety authorization<select className={`mt-1 block ${field}`} value={proposal} onChange={(event) => setProposal(event.target.value)}><option value="">Choose authorization</option>{proposals.data?.filter((entry) => entry.decision.authorization && entry.proposal.provenance === "postgres-simulated").map((entry) => <option value={entry.id} key={entry.id}>{entry.proposal.target.name} · {entry.id.slice(-8)}</option>)}</select></label>
        <button className={button} disabled={!token || !proposal || operation.isPending} onClick={() => operation.mutate("start")}>Queue simulation</button>
      </div>}
      <label className="text-xs text-slate-400">Saga<select className={`mt-1 block ${field}`} value={id} onChange={(event) => setId(event.target.value)}><option value="">Choose Saga</option>{sagas.data?.map((entry) => <option key={entry.id} value={entry.id}>{label(entry.status)} · {entry.id.slice(-8)}</option>)}</select></label>
      {(operation.error || detail.error) && <p role="alert" className="text-amber-200">{(operation.error || detail.error)?.message}</p>}
      {item && <div className="space-y-4">
        <div className="rounded border border-slate-800 p-3">
          <h3 className="font-medium text-white">{item.authorization.target.kind}/{item.authorization.target.name} · {item.authorization.target.namespace}</h3>
          <p>{label(item.status)} · {item.provenance} {item.reason && `· ${label(item.reason)}`}</p>
          <p>Simulated review {item.pull_request.status} · CI {item.ci ?? "pending"} · Sync {item.sync ?? "pending"}</p>
          <dl className="grid gap-1 break-all text-xs sm:grid-cols-[auto_1fr] sm:gap-x-4">
            <dt>Safety approval</dt><dd className="font-mono">{item.authorization.approval_id}</dd>
            <dt>Expected base</dt><dd className="font-mono">{item.authorization.revision}</dd>
            <dt>Desired revision</dt><dd className="font-mono">{item.desired_revision ?? "Pending"}</dd>
            <dt>Applied revision</dt><dd className="font-mono">{item.applied_revision ?? "Pending"}</dd>
          </dl>
          {item.authorization.fields.map((edit) => <p key={edit.path.join(".")} className="break-all font-mono text-xs">{edit.path.join(".")} · {edit.after} → {edit.before}</p>)}
          {incident.data && <p>Incident state {incident.data.status}</p>}
          <a className="text-sky-300 underline" href={`?incident=${encodeURIComponent(item.authorization.incident_id)}#investigations`}>Inspect incident</a>
        </div>
        {item.verification && <div className="rounded border border-slate-800 p-3">
          <h3 className="font-medium text-white">Recovery verification</h3>
          <p>{label(item.verification.status)} · Hold window {item.verification.hold_seconds}s</p>
          <p>Cause removed {item.verification.cause_removed ? "yes" : "no"} · Symptoms resolved {item.verification.symptoms_resolved == null ? "unknown" : item.verification.symptoms_resolved ? "yes" : "no"}</p>
          {item.verification.sustaining_mechanism && <p>{label(item.verification.sustaining_mechanism)}</p>}
          {item.verification.window && <div className="mt-2">
            <p>{time(item.verification.window.start)} to {time(item.verification.window.end)}</p>
            <p>{item.verification.window.coverage_seconds}s covered · {item.verification.window.eligible} eligible · {item.verification.window.failed} failed</p>
            {item.verification.window.sli != null && <p>Availability {(Number(item.verification.window.sli) * 100).toFixed(2)}% · Burn {item.verification.window.burn ?? "Unknown"}</p>}
          </div>}
          {!!item.verification.evidence_ids.length && <details className="mt-2">
            <summary>{item.verification.evidence_ids.length} supporting evidence references</summary>
            <ul className="mt-2 space-y-1">{item.verification.evidence_ids.map((evidence) => <li key={evidence}><a className="break-all text-sky-300 underline" href={api.evidenceUrl(evidence)}>{evidence}</a></li>)}</ul>
          </details>}
        </div>}
        {!!actions.length && <div className="flex flex-wrap gap-2"><input aria-label="Decision rationale" placeholder="Decision rationale" className={field} value={rationale} onChange={(event) => setRationale(event.target.value)} maxLength={500} />{actions.map((action) => <button className={button} key={action} disabled={!token || rationale.trim().length < 8 || operation.isPending} onClick={() => operation.mutate(action)}>{label(action)}</button>)}</div>}
        <div><h3 className="font-medium text-white">Saga history</h3><ol className="mt-2 space-y-1">{item.events?.map((event) => <li key={event.version}>{time(event.at)} · {label(event.kind)} · {label(event.details.status)}</li>)}</ol></div>
      </div>}
    </div>
  </Panel></section>;
}
