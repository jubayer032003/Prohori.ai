import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";

type NumberText = string | null;
interface WindowResult {
  state: string;
  eligible: number;
  failed: number;
  sli: NumberText;
  burn: NumberText;
  coverage_seconds: number;
}
interface Segment {
  id: string;
  eligible: number;
  failed: number;
  sli: NumberText;
}
export interface Evaluation {
  trace_id?: string;
  id: string;
  service: string;
  route: string | null;
  replay: string | null;
  evaluated_at: string;
  policy_version: string;
  incident_id?: string;
  objective: string;
  window: WindowResult;
  raw_sli: NumberText;
  tiers: Array<{ tier: number; threshold: string; long: WindowResult; short: WindowResult;
    long_exceeds: boolean | null; short_exceeds: boolean | null; triggered: boolean | null }>;
  exclusions: Array<{ rule: string; explanation: string; observations: number; logical_requests: number;
    evidence_ids: string[]; counterfactual: { sli: NumberText } }>;
  budget: { method: string; allowed: NumberText; remaining: NumberText; consumed: NumberText;
    observed_failures: number; window: WindowResult };
  latency: { sli: NumberText; p50: NumberText; p95: NumberText; p99: NumberText;
    measured: number; missing: number; violated: boolean | null };
  merchants: Segment[];
  routes: Segment[];
  unknown_merchant_requests: number;
  impact: { internal_error_rate: NumberText; user_error_rate: NumberText; load_amplification: NumberText;
    attempts_per_failed_request: NumberText; retry_attempts: number; canary_error_rate: NumberText;
    replicas?: Array<{ id: string; attempts: number; failed_attempts: number; state: string; coverage_seconds: number }>;
    canary_share: NumberText; shedding_rate: NumberText };
  detection: { condition: string; severity: string } | null;
  evidence_ids: string[];
}
export interface CounterEvaluation {
  tiers: Evaluation["tiers"];
  gaps: [string, string, string][];
  no_data_alert: boolean;
  evidence_ids: string[];
}
export interface Incident {
  id: string;
  severity: string;
  service: string;
  status?: string;
  condition: string;
  attribution: string;
  detected_at: string;
}

const field = "rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200";
const button = "rounded bg-emerald-500/15 px-4 py-2 text-sm text-emerald-300 disabled:opacity-50";
const pct = (value: NumberText) => value === null ? "Unavailable" : `${(Number(value) * 100).toFixed(4)}%`;
const burn = (value: NumberText) => value === null ? "Unavailable" : `${Number(value).toFixed(3)}×`;
const label = (value: string) => value.replaceAll("_", " ");
const bst = (time: string) => new Date(time).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

export function Reliability() {
  const services = useQuery({ queryKey: ["services"], queryFn: api.services });
  const scenarios = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const replays = useQuery({ queryKey: ["replays"], queryFn: api.replays, refetchInterval: 5000 });
  const incidents = useQuery({ queryKey: ["incidents"], queryFn: api.incidents, refetchInterval: 5000 });
  const monitoring = useQuery({ queryKey: ["monitoring"], queryFn: api.monitoring, refetchInterval: 5000 });
  const [service, setService] = useState("gateway-edge");
  const latestJob = monitoring.data?.jobs.find((job) => job.service_id === service && job.evaluation_id);
  const latestAutomatic = useQuery({
    queryKey: ["automatic-evaluation", latestJob?.evaluation_id],
    queryFn: () => api.evaluation(latestJob!.evaluation_id!),
    enabled: Boolean(latestJob?.evaluation_id),
  });
  const [replay, setReplay] = useState("");
  const [route, setRoute] = useState("");
  const [minutes, setMinutes] = useState(5);
  const [objective, setObjective] = useState(99.9);
  const [latency, setLatency] = useState(250);
  const [minimum, setMinimum] = useState(100);
  const [method, setMethod] = useState("occurrences");
  const [savedDefaults, setSavedDefaults] = useState(false);
  const [merchantFilter, setMerchantFilter] = useState("");
  const [previous, setPrevious] = useState<Evaluation>();
  const [policyDraft, setPolicyDraft] = useState<string>();
  const policy = useQuery({
    queryKey: ["reliability-policy", service], queryFn: () => api.reliabilityPolicy(service),
  });
  const policySave = useMutation({
    mutationFn: ({ text, dryRun }: { text: string; dryRun: boolean }) => {
      const options: unknown = JSON.parse(text);
      if (!options || typeof options !== "object" || Array.isArray(options)) {
        throw new Error("Policy overrides must be a JSON object");
      }
      return api.saveReliabilityPolicy(service, { ...options, dry_run: dryRun });
    },
    onSuccess: () => { void policy.refetch(); },
  });
  const evaluation = useMutation({
    mutationFn: api.evaluate,
    onSuccess: () => { void incidents.refetch(); },
  });
  const result = evaluation.data;
  const counters = useMutation({ mutationFn: api.counterEvaluation });
  function run(dryRun: boolean, reuseWindow = false) {
    setPrevious(result);
    evaluation.mutate({
      service, replay: replay || null, route: route || null, dry_run: dryRun,
      ...(savedDefaults ? {} : { minutes, target: objective / 100, method, minimum, latency_ms: latency }),
      end: reuseWindow ? result?.evaluated_at : undefined,
    });
  }
  return <section id="reliability" className="space-y-5 scroll-mt-6">
    <div>
      <h2 className="text-2xl font-semibold text-white">Reliability</h2>
      <p className="mt-1 text-sm text-slate-400">Evaluate stored requests and inspect the evidence behind alert decisions.</p>
    </div>
    <Panel title="Live monitoring">
      {monitoring.isError && <p role="alert">Monitoring status unavailable.</p>}
      {monitoring.isPending && <p role="status">Loading monitoring status…</p>}
      {monitoring.data && <div className="space-y-2 text-sm">
        <p>{monitoring.data.ingestion_enabled ? "Acquisition enabled" : "Acquisition disabled"} · {monitoring.data.scheduled_services.join(", ") || "No services scheduled"}</p>
        {monitoring.data.ingestion && <p>Watermark {bst(monitoring.data.ingestion.watermark)} · {monitoring.data.ingestion.error ?? "No scan error recorded"} · {monitoring.data.ingestion.rejected} rejected</p>}
        {latestJob && <p>Last automatic evaluation for {service} · {bst(latestJob.scheduled_at)}
          {monitoring.data.scheduled_services.includes(service) && <span> · Next nominal run {bst(new Date(
            Date.parse(latestJob.scheduled_at) + 1000 * (monitoring.data.interval_seconds + monitoring.data.allowed_lateness_seconds),
          ).toISOString())}</span>}
        </p>}
        {latestAutomatic.data && <p>Policy {latestAutomatic.data.policy_version.slice(0, 12)} ·
          {" "}{latestAutomatic.data.window.coverage_seconds}s covered · {label(latestAutomatic.data.window.state)}</p>}
        {monitoring.data.jobs.slice(0, 5).map((job) => <p key={job.service_id + job.scheduled_at}>
          {job.service_id} · {bst(job.scheduled_at)} · {job.status} · {job.attempts} attempts {job.error && `· ${job.error}`}
        </p>)}
      </div>}
    </Panel>
    <Panel title="Evaluation scope and policy">
      <form className="flex flex-wrap items-end gap-3" onSubmit={(event) => { event.preventDefault(); run(true); }}>
        <label className="grid gap-1 text-xs">Service<select className={field} value={service} onChange={(e) => { setService(e.target.value); setPolicyDraft(undefined); policySave.reset(); }}>
          {(services.data ?? []).map((item) => <option key={item.id}>{item.id}</option>)}
        </select></label>
        <label className="grid gap-1 text-xs">Data source<select className={field} value={replay} onChange={(e) => setReplay(e.target.value)}>
          <option value="">Stored live requests</option>
          {replays.data?.filter((item) => item.status === "completed").map((item) =>
            <option key={item.id} value={item.id}>{item.scenario_id} · {item.id.slice(-8)} · {scenarios.data?.find((scenario) => scenario.id === item.scenario_id)?.provenance ?? "replay"}</option>)}
        </select></label>
        <label className="grid gap-1 text-xs">Route<input className={field} value={route} placeholder="All routes" maxLength={200} onChange={(e) => setRoute(e.target.value)} /></label>
        <label className="grid gap-1 text-xs">Window (minutes)<input className={field} type="number" required min="1" max="43200" value={minutes} onChange={(e) => setMinutes(e.target.valueAsNumber)} /></label>
        <label className="grid gap-1 text-xs">Objective (%)<input className={field} type="number" required min="0.001" max="99.999" step="0.001" value={objective} onChange={(e) => setObjective(e.target.valueAsNumber)} /></label>
        <label className="grid gap-1 text-xs">Latency (ms)<input className={field} type="number" required min="1" value={latency} onChange={(e) => setLatency(e.target.valueAsNumber)} /></label>
        <label className="grid gap-1 text-xs">Minimum requests<input className={field} type="number" required min="1" value={minimum} onChange={(e) => setMinimum(e.target.valueAsNumber)} /></label>
        <label className="grid gap-1 text-xs">Budget method<select className={field} value={method} onChange={(e) => setMethod(e.target.value)}><option value="occurrences">Occurrences</option><option value="timeslices">Timeslices</option></select></label>
        <label className="flex items-center gap-2 py-2 text-xs"><input type="checkbox" checked={savedDefaults} onChange={(e) => setSavedDefaults(e.target.checked)} />Use saved policy defaults</label>
        <button className={button} disabled={evaluation.isPending}>Evaluate</button>
        {result && result.service === service && result.route === (route || null) && result.replay === (replay || null) &&
          <button className={button} disabled={evaluation.isPending} type="button" onClick={(e) => {
            if (e.currentTarget.form?.reportValidity()) run(true, true);
          }}>Recompute at prior time</button>}
        <button className={button} disabled={evaluation.isPending} type="button" onClick={(e) => {
          if (e.currentTarget.form?.reportValidity()) run(false);
        }}>Evaluate and record</button>
        <button className={button} disabled={!route || counters.isPending} type="button"
          onClick={() => counters.mutate({ service, route, replay })}>Evaluate route counters</button>
      </form>
      {evaluation.isPending && <p role="status" className="mt-4 text-sm">Evaluating stored observations…</p>}
      {evaluation.isError && <p role="alert" className="mt-4 text-sm text-amber-300">{evaluation.error.message}</p>}
    </Panel>
    <details className="rounded-xl border border-slate-800 p-4">
      <summary className="cursor-pointer text-sm font-medium text-slate-200">Service policy defaults and overrides</summary>
      {policy.isPending && <p role="status">Loading policy…</p>}
      {policy.isError && <p role="alert">Policy unavailable.</p>}
      {policy.data && <div className="mt-3 grid gap-3 md:grid-cols-2">
        <div><p className="mb-1 text-xs text-slate-400">Base defaults · revision {policy.data.revision.slice(0, 12)}</p>
          <pre className="max-h-56 overflow-auto rounded bg-slate-950 p-2 text-xs">{JSON.stringify(policy.data.defaults, null, 2)}</pre>
        </div>
        <div><label className="mb-1 grid gap-1 text-xs">Service overrides (JSON)
          <textarea rows={7} className={`${field} font-mono`} value={policyDraft ?? JSON.stringify(policy.data.overrides, null, 2)} onChange={(e) => setPolicyDraft(e.target.value)} />
        </label>
        <p className="my-2 text-xs text-slate-400">Keys include target, minimum, tiers, budget_days, exclusions, latency_ms and method. Evaluation controls can override saved values for one run.</p>
        <div className="flex gap-2">{[true, false].map((dryRun) => <button key={String(dryRun)} className={button} disabled={policySave.isPending}
          onClick={() => policySave.mutate({ text: policyDraft ?? JSON.stringify(policy.data.overrides), dryRun })}>{dryRun ? "Validate overrides" : "Save defaults"}</button>)}</div>
        {policySave.isError && <p role="alert" className="mt-2 text-xs text-amber-300">{policySave.error.message}</p>}
        {policySave.data && <p role="status" className="mt-2 text-xs">Policy revision {policySave.data.revision.slice(0, 12)} · {policySave.variables?.dryRun ? "validated" : "saved"}</p>}
        </div>
      </div>}
    </details>
    {counters.isError && <p role="alert" className="text-amber-300">{counters.error.message}</p>}
    {counters.data && <Panel title="Stored counter evaluation">
      <p className="text-sm">{counters.data.no_data_alert ? "Counter coverage alert" : "No counter coverage alert"} · {counters.data.evidence_ids.length} samples</p>
      {counters.data.tiers.map((tier) => <p className="py-1 text-sm" key={tier.tier}>Tier {tier.tier} · {burn(tier.long.burn)} long / {burn(tier.short.burn)} short · {tier.triggered === null ? "Undetermined" : tier.triggered ? "Triggered" : "Below alert condition"}</p>)}
      {counters.data.gaps.slice(0, 10).map(([start, end, reason]) => <p className="py-1 text-xs text-amber-300" key={`${start}-${end}-${reason}`}>{label(reason)} · {new Date(start).toLocaleTimeString("en-GB", { timeZone: "Asia/Dhaka" })} BST</p>)}
    </Panel>}
    {result && <>
      <div className="grid gap-4 md:grid-cols-3">
        <Panel title="Availability"><p className="text-2xl text-white">{pct(result.window.sli)}</p>
          <p className="text-sm text-slate-400">{result.window.failed} failed / {result.window.eligible} eligible · {label(result.window.state)}</p>
          <p className="text-sm text-slate-400">Objective {pct(result.objective)} · coverage {result.window.coverage_seconds}s</p>
          {previous && <p className="mt-2 text-xs">Previous {pct(previous.window.sli)} at {pct(previous.objective)} objective · {burn(previous.window.burn)} burn</p>}
        </Panel>
        <Panel title="Latency"><p className="text-2xl text-white">{pct(result.latency.sli)}</p>
          <p className="text-sm">{result.latency.measured} measured · {result.latency.missing} missing</p>
          <p className="text-sm">p50 / p95 / p99: {[result.latency.p50, result.latency.p95, result.latency.p99].map((item) => item === null ? "—" : `${item} ms`).join(" / ")}</p>
        </Panel>
        <Panel title="Error budget"><p className="text-2xl text-white">{result.budget.remaining ?? "Unavailable"}</p>
          <p className="text-sm">Remaining {result.budget.method} · {result.budget.observed_failures} observed failures · {pct(result.budget.consumed)} consumed</p>
          <p className="text-sm">{label(result.budget.window.state)} · {result.budget.window.coverage_seconds}s covered</p>
        </Panel>
      </div>
      <Panel title="Burn decisions">
        <div className="overflow-auto"><table className="w-full text-left text-sm">
          <thead className="text-slate-400"><tr>{["Tier", "Long window", "Short window", "Threshold", "Decision"].map((item) => <th className="p-2" key={item}>{item}</th>)}</tr></thead>
          <tbody>{result.tiers.map((tier) => <tr key={tier.tier} className="border-t border-slate-800">
            <td className="p-2">{tier.tier}</td><td className="p-2">{burn(tier.long.burn)} · {label(tier.long.state)}{tier.long_exceeds === true && " · exceeds"}</td>
            <td className="p-2">{burn(tier.short.burn)} · {label(tier.short.state)}{tier.short_exceeds === true && " · exceeds"}</td>
            <td className="p-2">{tier.threshold}×</td><td className="p-2">{tier.triggered === null ? "Undetermined" : tier.triggered ? "Triggered" : "Below alert condition"}</td>
          </tr>)}</tbody>
        </table></div>
        <p className="mt-3 text-xs text-slate-400">Policy version {result.policy_version.slice(0, 12)} · {result.detection ? `${result.detection.severity} ${label(result.detection.condition)}` : "No incident condition established"}</p>
      </Panel>
      <div className="grid gap-4 md:grid-cols-2">
        <Panel title="Exclusions">
          <p className="mb-3 text-sm">Raw attempt availability {pct(result.raw_sli)}</p>
          {result.exclusions.map((item) => <details className="border-t border-slate-800 py-2 text-sm" key={item.rule}>
            <summary>{label(item.rule)} · {item.observations} observations · {item.logical_requests} requests</summary>
            <p>{item.explanation}. Availability without this rule {pct(item.counterfactual.sli)}.</p>
            {item.evidence_ids.slice(0, 10).map((id) => <a className="mr-2 text-xs text-emerald-300" key={id} href={api.evidenceUrl(id)}>{id}</a>)}
          </details>)}
        </Panel>
        <Panel title="Internal and user-visible impact">
          <p className="text-sm">Internal attempt errors {pct(result.impact.internal_error_rate)} · user-visible errors {pct(result.impact.user_error_rate)}</p>
          <p className="text-sm">{result.impact.retry_attempts} retries · {burn(result.impact.load_amplification)} load · {result.impact.attempts_per_failed_request ?? "—"} attempts per failed request</p>
          <p className="text-sm">Canary errors {pct(result.impact.canary_error_rate)} · canary share {pct(result.impact.canary_share)} · shed {pct(result.impact.shedding_rate)}</p>
        </Panel>
        <Panel title="Merchant health">
          <input className={field} aria-label="Filter merchant IDs" placeholder="Filter merchant IDs" value={merchantFilter} onChange={(e) => setMerchantFilter(e.target.value)} />
          {result.merchants.filter((item) => item.id.toLowerCase().includes(merchantFilter.toLowerCase())).map((item) => <p className="border-b border-slate-800 py-2 text-sm" key={item.id}>{item.id} · {pct(item.sli)} · {item.failed}/{item.eligible} failed</p>)}
          <p className="mt-2 text-sm">{result.unknown_merchant_requests} eligible requests without merchant identity</p>
        </Panel>
        <Panel title="Routes and evidence">
          {result.routes.map((item) => <p className="border-b border-slate-800 py-2 text-sm" key={item.id}>{item.id} · {pct(item.sli)} · {item.failed}/{item.eligible} failed</p>)}
          <p className="mt-2 text-sm">{result.evidence_ids.length} evidence records</p>
          {result.evidence_ids.slice(0, 10).map((id) => <a className="mr-2 text-xs text-emerald-300" key={id} href={api.evidenceUrl(id)}>{id}</a>)}
        </Panel>
        <Panel title="Replica impact">
          {result.impact.replicas?.length ? result.impact.replicas.map((replica) =>
            <p className="border-b border-slate-800 py-2 text-sm" key={replica.id}>{replica.id} · {replica.state} · {replica.failed_attempts}/{replica.attempts} failed attempts · {replica.coverage_seconds}s covered</p>) :
            <p className="text-sm">Replica evidence unavailable.</p>}
        </Panel>
      </div>
    </>}
    <Panel title="Incident inbox">
      {incidents.isPending && <p role="status">Loading incidents…</p>}
      {incidents.isError && <p role="alert">Incident history unavailable.</p>}
      {incidents.data?.length === 0 && <p className="text-sm">No recorded incidents.</p>}
      {incidents.data?.map((item) => <div className="border-b border-slate-800 py-2 text-sm" key={item.id}>
        <a className="text-emerald-300" href={api.incidentUrl(item.id)}>{item.severity} · {item.service} · {label(item.condition)}</a>
        <p className="text-xs text-slate-400">{new Date(item.detected_at).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" })} BST · attribution {item.attribution}</p>
      </div>)}
    </Panel>
    <Panel title="Operator notifications">
      {monitoring.data?.notifications.length === 0 && <p className="text-sm">No notification deliveries recorded.</p>}
      {monitoring.data?.notifications.map((item) => <div key={item.id} className="border-b border-slate-800 py-2 text-sm">
        <a className="text-emerald-300" href={api.incidentUrl(item.incident_id)}>{item.severity} · {label(item.condition)}</a>
        <p>{item.status} · {item.attempts} attempts {item.delivered_at && `· ${bst(item.delivered_at)}`} {item.error && `· ${item.error}`}</p>
      </div>)}
    </Panel>
  </section>;
}
