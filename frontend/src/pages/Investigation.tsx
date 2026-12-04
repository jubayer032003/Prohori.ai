import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { useOperatorAuth } from "../context/operatorAuthContext";
import type { Candidate, Change, Investigation as InvestigationResult } from "../types/investigation";

const control = "rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200";
const actionButton = "rounded bg-emerald-500/15 px-4 py-2 text-sm text-emerald-300 disabled:opacity-50";
const label = (value: string) => value.replaceAll("_", " ");
const time = (value: string) => new Date(value).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

function Diff({ change }: { change: Change }) {
  return <div className="min-w-0 space-y-2 rounded border border-slate-800 p-3">
    <p className="break-all text-slate-100">{change.object.kind}/{change.object.name} · {change.object.namespace}</p>
    <p className="text-xs text-slate-400">{label(change.source)} · {change.provenance} · {change.effective_at ? time(change.effective_at) : "Effective time unavailable"}</p>
    <p className="break-all text-xs text-slate-400">{change.id} · {change.locator}</p>
    {Object.entries(change.metadata).map(([key, value]) => <p key={key} className="break-all text-xs text-slate-400">{label(key)} · {String(value)}</p>)}
    {change.fields.map((field) => <div className="break-all text-xs" key={JSON.stringify(field.path)}>
      <code>{field.path.join(".") || "Configuration"}</code> · {label(field.operation)}
      <div className="mt-1 grid gap-2 sm:grid-cols-2"><code className="rounded bg-red-950/40 p-2 text-red-200">{JSON.stringify(field.before)}</code><code className="rounded bg-emerald-950/40 p-2 text-emerald-200">{JSON.stringify(field.after)}</code></div>
    </div>)}
  </div>;
}

function CandidateCard({ candidate, selectEvidence }: { candidate: Candidate; selectEvidence: (id: string) => void }) {
  return <article className="space-y-2 rounded border border-slate-800 p-3 text-sm">
    <h4 className="font-medium text-white">{label(candidate.mechanism)} · {candidate.target ?? "Unknown target"}</h4>
    {candidate.change_id && <p className="break-all text-xs text-slate-400">Change {candidate.change_id}</p>}
    {candidate.reasons.map((reason) => <p className="text-emerald-300" key={reason}>{reason}</p>)}
    {candidate.missing.map((gap) => <p className="text-amber-200" key={gap}>{gap}</p>)}
    <div className="flex flex-wrap gap-2">{[...new Set([...candidate.evidence, ...candidate.contradictions])].map((id) =>
      <button type="button" className={`break-all text-left text-xs underline ${candidate.contradictions.includes(id) ? "text-red-300" : "text-sky-300"}`} key={id} onClick={() => selectEvidence(id)}>{id}</button>)}</div>
  </article>;
}

function ReviewForm({ data, refresh }: { data: InvestigationResult; refresh: () => void }) {
  const { token: sessionToken } = useOperatorAuth();
  const [token, setToken] = useState(sessionToken);
  const [rationale, setRationale] = useState("");
  const [action, setAction] = useState("request_evidence");
  const [candidate, setCandidate] = useState("");
  const review = useMutation({
    mutationFn: () => api.reviewAttribution(data.incident_id, action, {
      version: data.version, rationale, candidate_id: action === "correct" ? candidate : null,
    }, token),
    onSuccess: () => { setRationale(""); refresh(); },
  });
  if (!["proposed", "abstained", "more_evidence_requested"].includes(data.status)) return null;
  const eligible = data.decision?.candidates.filter((item) => item.eligible) ?? [];
  return <form className="space-y-2" onSubmit={(event) => { event.preventDefault(); review.mutate(); }}>
    <h3 className="font-semibold text-white">Operator review</h3>
    <div className="flex flex-wrap gap-2">
      <label className="text-xs text-slate-400">Decision<select className={`mt-1 block ${control}`} value={action} onChange={(event) => setAction(event.target.value)}>
        <option value="request_evidence">Request more evidence</option><option value="reject">Reject</option>
        {data.decision?.proposal && <option value="confirm">Confirm proposal</option>}
        {eligible.length > 0 && <option value="correct">Select an eligible correction</option>}
      </select></label>
      {action === "correct" && <label className="text-xs text-slate-400">Candidate<select className={`mt-1 block ${control}`} value={candidate} onChange={(event) => setCandidate(event.target.value)}>
        <option value="">Choose candidate</option>{eligible.map((item) => <option key={item.id} value={item.id}>{item.target} · {label(item.mechanism)} · {item.change_id}</option>)}
      </select></label>}
      <label className="text-xs text-slate-400">Demo operator token<input className={`mt-1 block ${control}`} type="password" autoComplete="off" value={token} onChange={(event) => setToken(event.target.value)} /></label>
    </div>
    <label className="block text-xs text-slate-400">Rationale<textarea className={`mt-1 block w-full ${control}`} value={rationale} onChange={(event) => setRationale(event.target.value)} maxLength={1000} /></label>
    <button className={actionButton} disabled={review.isPending || !token || rationale.trim().length < 8 || (action === "correct" && !candidate)}>Record decision</button>
    {review.error && <p role="alert" className="text-sm text-amber-200">{review.error.message}</p>}
  </form>;
}

export function Investigation() {
  const [incident, setIncident] = useState(() => new URLSearchParams(window.location.search).get("incident") ?? "");
  const [selectedEvidence, setSelectedEvidence] = useState("");
  const [filter, setFilter] = useState("all");
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents, refetchInterval: 5000 });
  const records = useQuery({ queryKey: ["investigation", incident], queryFn: () => api.investigations(incident), enabled: !!incident, refetchInterval: 3000 });
  const start = useMutation({ mutationFn: () => api.investigate(incident), onSuccess: () => { void records.refetch(); } });
  const data = records.data?.[0];
  const evidence = data?.correlation?.signals.find((item) => item.id === selectedEvidence);
  const proposal = data?.decision?.candidates.find((item) => item.id === data.decision?.proposal);
  const winningChange = data?.correlation?.changes.find((item) => item.id === proposal?.change_id);
  const sourceIncident = data?.context.incident;
  const evaluation = data?.context.evaluation;
  const timeline = data ? [
    { text: "Incident detected", at: sourceIncident?.detected_at },
    ...(data.events ?? []).map((event) => ({ text: label(event.type), at: event.at })),
    ...(data.correlation?.changes.flatMap((item) => [
      ...["authored_at", "committed_at", "merged_at", "synced_at"].map((key) => ({ text: `${item.object.name} · ${label(key)}`, at: typeof item.metadata[key] === "string" ? item.metadata[key] : undefined })),
      { text: `${item.object.name} effective`, at: item.effective_at },
    ]) ?? []), ...(data.correlation?.coverage.map((item) => ({ text: `${label(item.source)} searched`, at: item.retrieved_at })) ?? []),
  ].filter((item) => item.at).sort((a, b) => Date.parse(a.at!) - Date.parse(b.at!)) : [];

  return <section id="investigations" className="mt-10 scroll-mt-8">
    <Panel title="Incident investigations">
      <div className="space-y-5">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-xs text-slate-400">Detected incident<select className={`mt-1 block max-w-full ${control}`} value={incident} onChange={(event) => { setIncident(event.target.value); setSelectedEvidence(""); }}>
            <option value="">Choose an incident</option>{incidents.data?.map((item) => <option key={item.id} value={item.id}>{item.severity} · {item.service} · {time(item.detected_at)} · {item.id.slice(-8)}</option>)}
          </select></label>
          {incident && records.data?.length === 0 && <button className={actionButton} disabled={start.isPending} onClick={() => start.mutate()}>Queue investigation</button>}
        </div>
        {(incidents.error || records.error || start.error) && <p role="alert" className="text-sm text-amber-200">{(incidents.error || records.error || start.error)?.message}</p>}
        {data && <>
          <div><h3 className="font-semibold text-white">{sourceIncident?.severity} · {sourceIncident?.service} · {label(sourceIncident?.condition ?? "Observed incident")}</h3>
            <p className="break-all text-sm text-slate-400">{data.incident_id} · {label(data.status)} · Version {data.version}</p>
            {evaluation && <div className="mt-2 space-y-1 text-sm text-slate-300">
              <p>Observed {time(evaluation.window.start)} to {time(evaluation.window.end)}</p>
              <p>User-visible error rate {evaluation.impact.user_error_rate == null ? "Unavailable" : `${(100 * Number(evaluation.impact.user_error_rate)).toFixed(2)}%`}</p>
              {!!evaluation.impact.confirmed_services?.length && <p>Confirmed impact · {evaluation.impact.confirmed_services.join(", ")}</p>}
              {!!evaluation.impact.potential_services?.length && <p>Potential impact · {evaluation.impact.potential_services.join(", ")}</p>}
              {!!evaluation.impact.affected_pods?.length && <p>Affected replicas · {evaluation.impact.affected_pods.join(", ")}</p>}
            </div>}
            {data.error && <p role="alert" className="text-amber-200">{data.error}</p>}
          </div>
          {data.decision && <div className="space-y-2"><h3 className="font-semibold text-white">{proposal ? "Original proposal" : "Attribution withheld"}</h3>
            {proposal ? <CandidateCard candidate={proposal} selectEvidence={setSelectedEvidence} /> : <p className="text-amber-200">{label(data.decision.reason)}. {data.decision.review_question}</p>}
            {winningChange && <Diff change={winningChange} />}
          </div>}
          {!!data.decision?.candidates.length && <details open><summary className="cursor-pointer text-white">Compare candidates</summary><div className="mt-2 grid gap-2 xl:grid-cols-2">{data.decision.candidates.map((item) => <CandidateCard key={item.id} candidate={item} selectEvidence={setSelectedEvidence} />)}</div></details>}
          {data.correlation && <>
            <details open><summary className="cursor-pointer text-white">Search coverage</summary><div className="mt-2 grid gap-2 md:grid-cols-2 xl:grid-cols-4">{data.correlation.coverage.map((item, index) => <div className="rounded border border-slate-800 p-3 text-sm" key={`${item.source}-${index}`}><p className="text-white">{label(item.source)}</p><p>{item.status} · {item.count} records</p>{item.reason && <p className="text-xs text-amber-200">{item.reason}</p>}</div>)}</div></details>
            <details open><summary className="cursor-pointer text-white">Evidence explorer</summary>
              <label className="my-2 block text-xs text-slate-400">Signal <select value={filter} onChange={(event) => setFilter(event.target.value)} className={control}>{["all", "metric", "log", "trace"].map((item) => <option key={item}>{item}</option>)}</select></label>
              <div className="max-h-52 space-y-1 overflow-auto">{data.correlation.signals.filter((item) => filter === "all" || item.kind === filter).map((item) => <button key={item.id} type="button" className="block break-all text-left text-sm text-sky-300 hover:underline" onClick={() => setSelectedEvidence(item.id)}>{item.kind} · {item.service} · {item.id}</button>)}</div>
              {evidence && <div className="mt-2 space-y-1 break-all rounded border border-slate-800 p-3 text-xs"><p>{evidence.id} · {evidence.source} · {evidence.provenance} · {evidence.at && time(evidence.at)}</p><code>{evidence.locator}</code><p>{Object.entries(evidence.attributes).map(([key, value]) => `${label(key)}=${value}`).join(" · ")}</p>{evidence.source === "fixture-replay" && <a className="text-sky-300 underline" href={api.evidenceUrl(evidence.id)}>Open persisted record</a>}</div>}
            </details>
            <details><summary className="cursor-pointer text-white">Evidence gaps ({data.correlation.gaps.length})</summary><ul className="mt-2 max-h-48 list-inside list-disc overflow-auto text-sm text-amber-200">{data.correlation.gaps.map((gap, index) => <li key={index}>{gap}</li>)}</ul></details>
            <details><summary className="cursor-pointer text-white">Dependency and evidence relationships</summary><ul className="mt-2 space-y-1 break-all text-xs">{data.context.dependencies?.map(([from, to, route]) => <li key={`${from}/${to}/${route}`}>{from} → {to} · {route}</li>)}{data.correlation.links.map((link) => <li key={`${link.left}/${link.right}/${link.basis}`}><button className="text-sky-300 underline" onClick={() => setSelectedEvidence(link.left)}>{link.left}</button> · {label(link.basis)} · <button className="text-sky-300 underline" onClick={() => setSelectedEvidence(link.right)}>{link.right}</button></li>)}</ul></details>
            <details><summary className="cursor-pointer text-white">Configuration changes</summary><div className="mt-2 grid gap-2 xl:grid-cols-2">{data.correlation.changes.map((item) => <Diff key={`${item.source}/${item.id}`} change={item} />)}</div></details>
          </>}
          <details><summary className="cursor-pointer text-white">Timeline</summary><ol className="mt-2 space-y-1 text-sm">{timeline.map((item, index) => <li key={index}>{time(item.at!)} · {item.text}</li>)}</ol></details>
          <ReviewForm key={data.id} data={data} refresh={() => { void records.refetch(); }} />
          {data.reviews?.map((item) => <div className="rounded border border-slate-800 p-3 text-sm" key={item.version}>{item.actor} · {item.role} · {label(item.action)} · {time(item.at)}<p>{item.rationale}</p></div>)}
        </>}
      </div>
    </Panel>
  </section>;
}
