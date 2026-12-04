import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import type { AgentEvent, AgentSession, Autonomy } from "../types/agent";

const control = "rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200";
const button = "rounded border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200 disabled:opacity-40";
const label = (value: string) => value.replaceAll("_", " ");
const time = (value: string) => new Date(value).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";
const limits = ["steps", "model_calls", "tool_calls", "input_units", "output_total"];
const autonomyLabels: [Autonomy, string][] = [["L0", "Observe"], ["L1", "Suggest"], ["L2", "Act with approval"], ["L3", "Act within guardrails"]];

function Budget({ session, events }: { session: AgentSession; events: AgentEvent[] }) {
  const measured = events.filter((event) => event.kind === "agent_step" && event.input_tokens != null && event.output_tokens != null);
  const sum = measured.reduce((total, event) => total + event.input_tokens! + event.output_tokens!, 0);
  return <div className="rounded-lg border border-slate-800 p-4">
    <h3 className="mb-3 font-medium text-white">Execution budget</h3>
    <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">{limits.map((item) => <div key={item}>
      <p className="text-xs text-slate-400">{label(item)}</p>
      <p className="text-sm tabular-nums text-white">{session.usage[item]} / {session.limits[item]}</p>
      <progress className="h-1 w-full accent-emerald-400" value={session.usage[item]} max={session.limits[item]} />
    </div>)}</div>
    <p className="mt-3 text-xs text-slate-400">Provider-reported tokens {measured.length ? sum : "Unavailable"} · Rejections {session.usage.errors} · {session.deadline ? `Deadline ${time(session.deadline)}` : "Waiting for investigation evidence"}</p>
  </div>;
}

function Timeline({ events, incident }: { events: AgentEvent[]; incident: string }) {
  return <div className="space-y-2">
    <h3 className="font-medium text-white">Execution history</h3>
    {events.map((event) => <details key={event.version} className="rounded border border-slate-800 p-3">
      <summary className="cursor-pointer text-sm text-white">
        <span className="mr-2 text-slate-400">{event.step ? `Step ${event.step}` : `Event ${event.version}`}</span>
        {label(event.tool ?? event.kind)} {event.reason && <span className="ml-2 text-amber-200">{label(event.reason)}</span>}
        {event.suspicious_evidence && <span className="ml-2 text-amber-300">Suspicious evidence content</span>}
      </summary>
      <p className="mt-2 text-xs text-slate-400">{time(event.at)} {event.provider && `· ${event.provider} · ${label(event.provider_status ?? "unknown")}`} {event.duration_ms != null && `· ${event.duration_ms} ms`}</p>
      {event.arguments && <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap break-all rounded bg-slate-950 p-2 text-xs">{JSON.stringify(event.arguments, null, 2)}</pre>}
      {event.result && <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-all rounded bg-slate-950 p-2 text-xs">{JSON.stringify(event.result, null, 2)}</pre>}
      {!!event.evidence_ids?.length && <a className="mt-2 block text-xs text-sky-300 underline" href={`?incident=${encodeURIComponent(incident)}#investigations`}>Inspect {event.evidence_ids.length} evidence references</a>}
    </details>)}
  </div>;
}

function Checkpoint({ session, token, refresh }: { session: AgentSession; token: string; refresh: () => void }) {
  const [action, setAction] = useState("approve");
  const [rationale, setRationale] = useState("");
  const [candidate, setCandidate] = useState("");
  const checkpoint = session.checkpoint;
  const investigation = useQuery({ queryKey: ["investigation", session.incident_id], queryFn: () => api.investigations(session.incident_id), enabled: !!checkpoint });
  const review = useMutation({ mutationFn: () => api.agentReview(checkpoint!.id, { session_id: session.id, version: session.version, action, rationale,
    candidate_id: action === "correct" ? candidate : null }, token), onSuccess: refresh });
  if (!checkpoint) return null;
  return <form className="space-y-3 rounded border border-amber-700/50 p-4" onSubmit={(event) => { event.preventDefault(); review.mutate(); }}>
    <h3 className="font-medium text-amber-200">Human checkpoint · {label(checkpoint.status)}</h3>
    <p className="text-sm">{checkpoint.proposal.question ?? `${label(checkpoint.proposal.validated?.mechanism ?? checkpoint.proposal.kind)} · ${checkpoint.proposal.validated?.target ?? "Unknown target"}`}</p>
    <p className="text-xs text-slate-400">Requires {checkpoint.role} · Expires {time(checkpoint.expires_at)}</p>
    {checkpoint.response && <p className="text-sm">{checkpoint.response.actor} · {label(checkpoint.response.decision)} · {checkpoint.response.rationale}</p>}
    {checkpoint.status === "pending" && <div className="flex flex-wrap gap-2">
      <select aria-label="Checkpoint decision" className={control} value={action} onChange={(event) => setAction(event.target.value)}>
        <option value="approve">Approve proposal</option><option value="reject">Reject</option>
        {checkpoint.proposal.kind === "attribution" && <option value="correct">Select a supported correction</option>}
        <option value="request_evidence">Request evidence</option>
      </select>
      {action === "correct" && <select aria-label="Supported candidate" className={control} value={candidate} onChange={(event) => setCandidate(event.target.value)}>
        <option value="">Choose candidate</option>{investigation.data?.[0]?.decision?.candidates.filter((item) => item.eligible).map((item) => <option value={item.id} key={item.id}>{item.target} · {label(item.mechanism)}</option>)}
      </select>}
      <input className={control} aria-label="Decision rationale" placeholder="Decision rationale" maxLength={500} value={rationale} onChange={(event) => setRationale(event.target.value)} />
      <button className={button} disabled={!token || review.isPending || rationale.trim().length < 8 || (action === "correct" && !candidate)}>Record review</button>
    </div>}
    {review.error && <p role="alert" className="text-sm text-amber-200">{review.error.message}</p>}
  </form>;
}

export function Agent() {
  const [token, setToken] = useState("");
  const [incident, setIncident] = useState("");
  const [sessionId, setSessionId] = useState(() => new URLSearchParams(window.location.search).get("agentSession") ?? "");
  const [cancelRationale, setCancelRationale] = useState("");
  const status = useQuery({ queryKey: ["agent-status"], queryFn: api.agentStatus, refetchInterval: 3500 });
  const sessions = useQuery({ queryKey: ["agent-sessions"], queryFn: api.agentSessions, refetchInterval: 3500 });
  const registry = useQuery({ queryKey: ["agent-tools", status.data?.controls.version], queryFn: api.agentTools });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents });
  const active = sessions.data?.find((item) => item.id === sessionId);
  const timeline = useQuery({ queryKey: ["agent-events", sessionId], queryFn: () => api.agentTrajectory(sessionId), enabled: !!sessionId, refetchInterval: 3500 });
  const refresh = () => { void status.refetch(); void sessions.refetch(); void timeline.refetch(); };
  const start = useMutation({ mutationFn: () => api.agentStart(incident, token), onSuccess: (result) => { setSessionId(result.id); refresh(); } });
  const update = useMutation({ mutationFn: ({ path, value }: { path: "autonomy" | "kill-switch/activate" | "kill-switch/deactivate"; value?: Autonomy }) =>
    api.agentControls(path, { version: status.data!.controls.version, ...(value ? { autonomy: value } : {}) }, token), onSuccess: refresh });
  const cancel = useMutation({ mutationFn: () => api.agentCancel(sessionId, { version: active!.version, rationale: cancelRationale }, token), onSuccess: refresh });
  const switchState = status.data?.controls;
  const provider = status.data?.providers;
  const problem = status.error || sessions.error || timeline.error || registry.error || start.error || update.error || cancel.error;
  return <section id="agent" className="mt-10 scroll-mt-8"><Panel title="Agent command center">
    <div className="space-y-5">
      <div className="grid gap-3 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-800 p-4">
          <h3 className="font-medium text-white">Reasoning provider</h3>
          <p className="mt-2 text-sm">{provider ? `${provider.primary.provider} · ${provider.primary.model ?? "No model"} · ${label(provider.primary.status)}` : "Loading provider"}</p>
          {provider?.last_observed && <p className="mt-1 text-xs text-slate-400">Last call {label(provider.last_observed.status)} · {time(provider.last_observed.at)}</p>}
          {provider?.fallback && <p className="mt-1 text-xs text-slate-400">Fallback {provider.fallback.provider}</p>}
          <p className="mt-3 text-xs text-slate-400">{sessions.data?.filter((item) => item.state === "running" || item.state === "queued").length ?? 0} active · {sessions.data?.filter((item) => item.state === "waiting_for_review").length ?? 0} waiting for review in recent sessions</p>
        </div>
        <div className="rounded-lg border border-slate-800 p-4">
          <h3 className="font-medium text-white">Operator controls</h3>
          <label className="mt-2 block text-xs text-slate-400">Demo operator token<input type="password" className={`mt-1 block ${control}`} autoComplete="off" value={token} onChange={(event) => setToken(event.target.value)} /></label>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <select aria-label="Autonomy" className={control} disabled={!token || !switchState || update.isPending} value={switchState?.autonomy ?? "L0"}
              onChange={(event) => update.mutate({ path: "autonomy", value: event.target.value as Autonomy })}>
              {autonomyLabels.map(([level, description]) => <option key={level} value={level}>{level} · {description}</option>)}
            </select>
            <button className="rounded border border-red-500/50 bg-red-950 px-3 py-2 text-sm text-red-200 disabled:opacity-40" disabled={!token || !switchState || update.isPending}
              onClick={() => update.mutate({ path: switchState?.stopped ? "kill-switch/deactivate" : "kill-switch/activate" })}>{switchState?.stopped ? "Release emergency stop" : "Emergency stop"}</button>
          </div>
          <p className="mt-2 text-xs text-slate-400">Effective autonomy {switchState?.effective_autonomy ?? "Unavailable"} {switchState?.changed_at && `· ${switchState.actor} · ${time(switchState.changed_at)}`}</p>
        </div>
      </div>
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-xs text-slate-400">Incident<select className={`mt-1 block ${control}`} value={incident} onChange={(event) => setIncident(event.target.value)}>
          <option value="">Choose incident</option>{incidents.data?.map((item) => <option key={item.id} value={item.id}>{item.severity} · {item.service} · {item.id.slice(-8)}</option>)}
        </select></label>
        <button className={button} disabled={!incident || !token || switchState?.stopped || start.isPending} onClick={() => start.mutate()}>Start investigation</button>
        <label className="text-xs text-slate-400">Agent session<select className={`mt-1 block ${control}`} value={sessionId} onChange={(event) => setSessionId(event.target.value)}>
          <option value="">Choose session</option>{sessions.data?.map((item) => <option key={item.id} value={item.id}>{label(item.state)} · {item.incident_id.slice(-8)}</option>)}
        </select></label>
      </div>
      {problem && <p role="alert" className="text-sm text-amber-200">{problem.message}</p>}
      {active && <>
        <div><h3 className="break-all font-medium text-white">{active.id}</h3><p className="text-sm text-slate-400">{label(active.state)} {active.using_fallback && "· Rules fallback"} {active.reason && `· ${label(active.reason)}`}</p></div>
        <Budget session={active} events={timeline.data ?? []} />
        <Checkpoint key={active.id} session={active} token={token} refresh={refresh} />
        {["queued", "running", "paused", "waiting_for_review"].includes(active.state) && <div className="flex flex-wrap gap-2">
          <input className={control} aria-label="Cancellation rationale" placeholder="Cancellation rationale" value={cancelRationale} onChange={(event) => setCancelRationale(event.target.value)} maxLength={500} />
          <button className={button} disabled={!token || cancelRationale.trim().length < 8 || cancel.isPending} onClick={() => cancel.mutate()}>Cancel session</button>
        </div>}
        <Timeline events={timeline.data ?? []} incident={active.incident_id} />
      </>}
      <details className="rounded-lg border border-slate-800 p-3"><summary className="cursor-pointer text-sm text-white">Tool registry</summary>
        <div className="mt-3 grid gap-2 md:grid-cols-2">{registry.data?.items.map((tool) => <div className="rounded border border-slate-800 p-2 text-xs" key={tool.name}>
          <p className="text-white">{label(tool.name)}</p><p className="text-slate-400">{tool.purpose}</p>
          <p className={tool.permitted ? "text-emerald-300" : "text-amber-300"}>{label(tool.side_effect)} · {tool.minimum_autonomy} · {tool.timeout_seconds}s · {tool.permitted ? "Permitted" : "Blocked"}</p>
        </div>)}</div>
      </details>
    </div>
  </Panel></section>;
}
