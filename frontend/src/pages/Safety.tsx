import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { useOperatorAuth } from "../context/operatorAuthContext";

const field = "rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm";
const button = "rounded border border-emerald-700 px-3 py-2 text-sm text-emerald-200 disabled:opacity-40";
const label = (value: string) => value.replaceAll("_", " ");
const local = (value: string) => new Date(value).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

export function Safety() {
  const { token: sessionToken } = useOperatorAuth();
  const [incident, setIncident] = useState("");
  const [localToken, setLocalToken] = useState("");
  const token = localToken || sessionToken;
  const setToken = setLocalToken;
  const [identity, setIdentity] = useState("");
  const [rationale, setRationale] = useState("");
  const records = useQuery({ queryKey: ["safety-evaluations"], queryFn: api.safetyEvaluations, refetchInterval: 5000 });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents });
  const item = records.data?.find((record) => record.id === identity);
  const history = useQuery({ queryKey: ["safety-history", identity], queryFn: () => api.safetyHistory(identity), enabled: !!identity, refetchInterval: 5000 });
  const work = useMutation({ mutationFn: (action: "propose" | "evaluate" | "approve" | "reject" | "revoke") => {
    if (action === "propose") return api.safetyProposal(incident, token);
    if (action === "evaluate") return api.safetyEvaluate(identity, token);
    return api.safetyApproval(identity, { version: item!.version, action, rationale }, token);
  }, onSuccess: () => { void records.refetch(); void history.refetch(); } });
  return <section id="safety" className="mt-10 scroll-mt-8"><Panel title="Operational safety">
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-xs text-slate-400">Demo operator token<input className={`mt-1 block ${field}`} type="password" value={token} onChange={(event) => setToken(event.target.value)} /></label>
        <label className="text-xs text-slate-400">Incident<select className={`mt-1 block ${field}`} value={incident} onChange={(event) => setIncident(event.target.value)}><option value="">Choose incident</option>{incidents.data?.map((entry) => <option key={entry.id} value={entry.id}>{entry.service} · {entry.id.slice(-8)}</option>)}</select></label>
        <button className={button} disabled={!token || !incident || work.isPending} onClick={() => work.mutate("propose")}>Evaluate restoration proposal</button>
      </div>
      <label className="block text-xs text-slate-400">Safety evaluation<select className={`mt-1 block ${field}`} value={identity} onChange={(event) => setIdentity(event.target.value)}><option value="">Choose evaluation</option>{records.data?.map((record) => <option key={record.id} value={record.id}>{record.proposal.target.name} · {label(record.decision.status)} · {record.id.slice(-8)}</option>)}</select></label>
      {(work.error || records.error) && <p role="alert" className="text-amber-200">{(work.error || records.error)?.message}</p>}
      {item && <div className="space-y-4 text-sm">
        <div className="rounded border border-slate-800 p-3"><h3 className="font-medium text-white">{item.proposal.target.kind}/{item.proposal.target.name} · {item.proposal.target.namespace}</h3>
          <p>Latest recorded decision · {label(item.decision.status)} · {item.decision.policy_version} · {item.proposal.provenance}</p>
          <p>Revision {item.proposal.revision ?? "Unavailable"} · Risk {item.decision.risk ?? "Unknown"}</p>
          {item.proposal.fields.map((entry) => <p key={entry.path.join(".")} className="break-all pt-1 font-mono text-xs">{entry.path.join(".")} · {entry.after} → {entry.before}</p>)}
          <a className="text-sky-300 underline" href={`?incident=${encodeURIComponent(item.proposal.incident_id)}#investigations`}>Inspect attribution evidence</a>
        </div>
        <ol className="grid gap-2 md:grid-cols-2">{item.decision.guards.map((guard) => <li key={guard.id} className="rounded border border-slate-800 p-3"><p className="text-white">{label(guard.id)} · {label(guard.outcome)}</p><p className="text-slate-400">{guard.reason}</p></li>)}</ol>
        {item.approval && <div className="space-y-2 rounded border border-slate-800 p-3"><p>Approval {item.approval.status} · expires {local(item.approval.expires_at)}</p>
          {item.approval.rationale && <p>{item.approval.actor} · {item.approval.rationale}</p>}
          <input className={field} aria-label="Approval rationale" placeholder="Approval rationale" maxLength={500} value={rationale} onChange={(event) => setRationale(event.target.value)} />
          <div className="flex flex-wrap gap-2">{(["approve", "reject", "revoke"] as const).map((action) => <button key={action} className={button} disabled={!token || rationale.trim().length < 8 || work.isPending || (action === "revoke" ? !["pending", "approved"].includes(item.approval!.status) : item.approval!.status !== "pending")} onClick={() => work.mutate(action)}>{label(action)}</button>)}</div>
        </div>}
        <button className={button} disabled={!token || work.isPending} onClick={() => work.mutate("evaluate")}>Revalidate current state</button>
        {item.decision.authorization && <p>Authorization expires {local(item.decision.authorization.expires_at)}. Ready to execute in <a className="text-emerald-300 underline" href="#remediation">Remediation</a>.</p>}
        {!!history.data?.history.length && <div><h3 className="font-medium text-white">Audit history</h3><ol className="mt-2 space-y-1">{history.data.history.map((event) => <li key={event.version}>{local(event.at)} · {label(event.type)} · {label(event.status)}</li>)}</ol></div>}
      </div>}
    </div>
  </Panel></section>;
}
