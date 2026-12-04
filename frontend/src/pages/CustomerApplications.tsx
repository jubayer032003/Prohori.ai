import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Clipboard,
  CloudCog,
  KeyRound,
  LogOut,
  Plus,
  RefreshCw,
  Search,
} from "lucide-react";
import { customerApi } from "../api/customer";
import { ApiError } from "../api/client";
import { Button } from "../components/ui/Button";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { formatBst, formatBurn, formatHumanLabel, formatMs, formatPct, formatRelativeAge } from "../lib/format";
import type {
  ConnectionReadiness,
  InvestigateIncidentResponse,
  ProjectSummary,
  ProjectTelemetrySignal,
} from "../types/customer";

type PortalTab = "overview" | "setup" | "telemetry" | "incidents" | "keys";
type AuthMode = "login" | "register";

const inputClass =
  "w-full rounded-md border border-border-subtle bg-canvas px-3 py-2 text-sm text-ink-primary outline-none transition focus:border-brand";

function readinessTone(readiness: ConnectionReadiness | undefined) {
  if (readiness === "connected") return "success" as const;
  if (readiness === "partially_connected" || readiness === "stale") return "warning" as const;
  if (readiness === "disabled") return "danger" as const;
  return "neutral" as const;
}

function signalReceived(value: boolean | { received: boolean } | undefined): boolean {
  return typeof value === "boolean" ? value : Boolean(value?.received);
}

function AuthGate() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");

  const auth = useMutation({
    mutationFn: () =>
      mode === "login"
        ? customerApi.login({ email, password })
        : customerApi.register({
            email,
            password,
            display_name: displayName,
            workspace_name: workspaceName || undefined,
          }),
    onSuccess: async (session) => {
      queryClient.setQueryData(["customer", "me"], {
        user: session.user,
        workspaces: [session.workspace],
        csrf_token: session.csrf_token,
      });
      await queryClient.invalidateQueries({ queryKey: ["customer"] });
      toast.push({ title: mode === "login" ? "Signed in" : "Workspace created", tone: "success" });
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    auth.mutate();
  }

  return (
    <div className="mx-auto grid min-h-[68vh] max-w-5xl items-center gap-8 lg:grid-cols-[1.05fr_.95fr]">
      <div>
        <div className="inline-flex items-center gap-2 rounded-full border border-brand/30 bg-brand/10 px-3 py-1 text-xs font-medium text-brand">
          <CloudCog className="size-3.5" /> Customer application integration
        </div>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight text-ink-primary">
          Observe your application with evidence you control.
        </h1>
        <p className="mt-3 max-w-xl text-sm leading-6 text-ink-secondary">
          Create a project, send standard OpenTelemetry signals, and investigate reliability incidents without granting infrastructure write access.
        </p>
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          {["Authenticated OTLP", "Project isolation", "Bounded AI investigation"].map((label) => (
            <div key={label} className="rounded-lg border border-border-subtle bg-surface px-3 py-3 text-xs text-ink-primary">
              <Check className="mb-2 size-4 text-tone-success" /> {label}
            </div>
          ))}
        </div>
      </div>

      <Panel
        title={mode === "login" ? "Sign in to PROHORI" : "Create your workspace"}
        subtitle="Customer sessions are separate from operator authority."
      >
        <div className="mb-4 grid grid-cols-2 rounded-md bg-surface-secondary p-1">
          {(["login", "register"] as const).map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setMode(value)}
              className={`rounded px-3 py-1.5 text-xs font-medium ${mode === value ? "bg-surface text-ink-primary shadow-sm" : "text-ink-secondary"}`}
            >
              {value === "login" ? "Sign in" : "Register"}
            </button>
          ))}
        </div>
        <form className="space-y-3" onSubmit={submit}>
          {mode === "register" && (
            <>
              <label className="block text-xs font-medium text-ink-secondary">
                Display name
                <input className={`${inputClass} mt-1`} required value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
              </label>
              <label className="block text-xs font-medium text-ink-secondary">
                Workspace name
                <input className={`${inputClass} mt-1`} value={workspaceName} onChange={(e) => setWorkspaceName(e.target.value)} placeholder="My team" />
              </label>
            </>
          )}
          <label className="block text-xs font-medium text-ink-secondary">
            Email
            <input className={`${inputClass} mt-1`} required type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label className="block text-xs font-medium text-ink-secondary">
            Password
            <input className={`${inputClass} mt-1`} required minLength={12} type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          {auth.isError && <ErrorState error={auth.error} title="Authentication failed" />}
          <Button className="w-full" type="submit" variant="primary" loading={auth.isPending}>
            {mode === "login" ? "Sign in" : "Create account"}
          </Button>
        </form>
      </Panel>
    </div>
  );
}

function CreateProject({ workspaceId, onCreated }: { workspaceId?: string; onCreated: (project: ProjectSummary, secret?: string) => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [technology, setTechnology] = useState("nodejs");
  const mutation = useMutation({
    mutationFn: () => customerApi.createProject({ name, workspace_id: workspaceId, default_environment: "development", technology }),
    onSuccess: (result) => {
      onCreated(result.project, result.api_key?.secret);
      setName("");
      setOpen(false);
    },
  });

  if (!open) {
    return <Button variant="primary" size="sm" icon={<Plus className="size-3.5" />} onClick={() => setOpen(true)}>New project</Button>;
  }
  return (
    <form
      className="flex flex-wrap items-end gap-2 rounded-lg border border-brand/30 bg-brand/5 p-3"
      onSubmit={(event) => { event.preventDefault(); mutation.mutate(); }}
    >
      <label className="min-w-48 flex-1 text-xs text-ink-secondary">Project name<input autoFocus required className={`${inputClass} mt-1`} value={name} onChange={(e) => setName(e.target.value)} placeholder="DemoShop" /></label>
      <label className="min-w-40 text-xs text-ink-secondary">Technology<select className={`${inputClass} mt-1`} value={technology} onChange={(e) => setTechnology(e.target.value)}><option value="nodejs">Node.js</option><option value="python">Python</option><option value="generic-otlp">Generic OTLP</option></select></label>
      <Button type="submit" variant="primary" size="sm" loading={mutation.isPending}>Create</Button>
      <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
      {mutation.isError && <div className="w-full"><ErrorState error={mutation.error} title="Project creation failed" /></div>}
    </form>
  );
}

function SecretBanner({ secret, onDismiss }: { secret: string; onDismiss: () => void }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    await navigator.clipboard.writeText(secret);
    setCopied(true);
  }
  return (
    <div role="status" className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-ink-primary">Save this ingestion key now</p>
          <p className="mt-1 text-xs text-ink-secondary">It is shown once. It grants telemetry ingestion only—not dashboard or remediation access.</p>
        </div>
        <Button size="sm" variant="ghost" onClick={onDismiss}>I saved it</Button>
      </div>
      <div className="mt-3 flex gap-2">
        <code className="min-w-0 flex-1 overflow-x-auto rounded-md border border-border-subtle bg-canvas px-3 py-2 text-xs text-ink-primary">{secret}</code>
        <Button size="sm" icon={copied ? <Check className="size-3.5" /> : <Clipboard className="size-3.5" />} onClick={() => void copy()}>{copied ? "Copied" : "Copy"}</Button>
      </div>
    </div>
  );
}

function SetupPanel({ project, endpoint, secret }: { project: ProjectSummary; endpoint: string; secret: string | null }) {
  const env = project.default_environment || "development";
  const header = secret ? `Authorization=Bearer ${secret}` : "Authorization=Bearer <YOUR_KEY>";
  const commands = project.technology === "python"
    ? `pip install opentelemetry-distro opentelemetry-exporter-otlp\nopentelemetry-bootstrap -a install\n$env:OTEL_SERVICE_NAME="my-service"\n$env:OTEL_EXPORTER_OTLP_ENDPOINT="${endpoint}"\n$env:OTEL_EXPORTER_OTLP_HEADERS="${header}"\n$env:OTEL_RESOURCE_ATTRIBUTES="deployment.environment.name=${env}"\nopentelemetry-instrument uvicorn app:app`
    : `pnpm add @opentelemetry/api @opentelemetry/auto-instrumentations-node @opentelemetry/exporter-trace-otlp-proto\n$env:OTEL_SERVICE_NAME="my-service"\n$env:OTEL_EXPORTER_OTLP_PROTOCOL="http/protobuf"\n$env:OTEL_EXPORTER_OTLP_ENDPOINT="${endpoint}"\n$env:OTEL_EXPORTER_OTLP_HEADERS="${header}"\n$env:OTEL_RESOURCE_ATTRIBUTES="deployment.environment.name=${env}"\nnode --import ./instrumentation.mjs server.mjs`;
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_280px]">
      <Panel title={`${project.technology === "python" ? "Python" : "Node.js"} quick start`} subtitle="Standard OTLP/HTTP protobuf; the gateway derives project scope from the key.">
        <pre className="overflow-x-auto whitespace-pre-wrap rounded-md border border-border-subtle bg-canvas p-4 font-mono text-xs leading-6 text-ink-primary">{commands}</pre>
      </Panel>
      <Panel title="Signal checklist" subtitle="Connection status requires recent persisted telemetry.">
        <ol className="space-y-3 text-xs text-ink-secondary">
          <li><strong className="text-ink-primary">1. Traces:</strong> enable HTTP auto-instrumentation.</li>
          <li><strong className="text-ink-primary">2. Metrics:</strong> configure the OTLP metric reader.</li>
          <li><strong className="text-ink-primary">3. Logs:</strong> attach an OTLP log exporter or SDK handler.</li>
          <li><strong className="text-ink-primary">4. Verify:</strong> generate traffic, then wait for this page to report accepted signals.</li>
        </ol>
      </Panel>
    </div>
  );
}

export function CustomerApplications() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [tab, setTab] = useState<PortalTab>("overview");
  const [telemetrySignal, setTelemetrySignal] = useState<ProjectTelemetrySignal>("traces");
  const [revealedSecret, setRevealedSecret] = useState<string | null>(null);
  const [investigation, setInvestigation] = useState<InvestigateIncidentResponse | null>(null);

  const me = useQuery({ queryKey: ["customer", "me"], queryFn: ({ signal }) => customerApi.me(signal), retry: false });
  const authenticated = me.isSuccess;
  const projects = useQuery({ queryKey: ["customer", "projects"], queryFn: ({ signal }) => customerApi.listProjects(signal), enabled: authenticated });

  useEffect(() => {
    const items = projects.data?.items ?? [];
    if (!selectedProjectId && items[0]) setSelectedProjectId(items[0].id);
    if (selectedProjectId && !items.some((item) => item.id === selectedProjectId)) setSelectedProjectId(items[0]?.id ?? null);
  }, [projects.data, selectedProjectId]);

  const selectedProject = useMemo(() => projects.data?.items.find((item) => item.id === selectedProjectId) ?? null, [projects.data, selectedProjectId]);
  const projectId = selectedProject?.id ?? null;
  const status = useQuery({ queryKey: ["customer", "project", projectId, "integration-status"], queryFn: ({ signal }) => customerApi.getIntegrationStatus(projectId!, signal), enabled: Boolean(projectId), refetchInterval: 10_000 });
  const services = useQuery({ queryKey: ["customer", "project", projectId, "services"], queryFn: ({ signal }) => customerApi.listProjectServices(projectId!, signal), enabled: Boolean(projectId), refetchInterval: 10_000 });
  const reliability = useQuery({ queryKey: ["customer", "project", projectId, "reliability"], queryFn: ({ signal }) => customerApi.getProjectReliability(projectId!, { minutes: 60 }, signal), enabled: Boolean(projectId), refetchInterval: 15_000 });
  const errors = useQuery({ queryKey: ["customer", "project", projectId, "errors"], queryFn: ({ signal }) => customerApi.listProjectErrors(projectId!, { limit: 20 }, signal), enabled: Boolean(projectId), refetchInterval: 15_000 });
  const incidents = useQuery({ queryKey: ["customer", "project", projectId, "incidents"], queryFn: ({ signal }) => customerApi.listProjectIncidents(projectId!, signal), enabled: Boolean(projectId), refetchInterval: 10_000 });
  const keys = useQuery({ queryKey: ["customer", "project", projectId, "keys"], queryFn: ({ signal }) => customerApi.listKeys(projectId!, signal), enabled: Boolean(projectId) });
  const telemetry = useQuery({ queryKey: ["customer", "project", projectId, "telemetry", telemetrySignal], queryFn: ({ signal }) => customerApi.getProjectTelemetry(projectId!, { signal: telemetrySignal, limit: 30 }, signal), enabled: Boolean(projectId && tab === "telemetry"), refetchInterval: 10_000 });

  const logout = useMutation({ mutationFn: customerApi.logout, onSuccess: () => { queryClient.removeQueries({ queryKey: ["customer"] }); setSelectedProjectId(null); } });
  const createKey = useMutation({ mutationFn: () => customerApi.createKey(projectId!, { name: "Default integration", environment: selectedProject?.default_environment }), onSuccess: async (result) => { setRevealedSecret(result.secret); await queryClient.invalidateQueries({ queryKey: ["customer", "project", projectId] }); } });
  const revokeKey = useMutation({ mutationFn: (keyId: string) => customerApi.revokeKey(projectId!, keyId), onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["customer", "project", projectId] }); toast.push({ title: "Ingestion key revoked", tone: "success" }); } });
  const investigate = useMutation({ mutationFn: (incidentId: string) => customerApi.investigateProjectIncident(projectId!, incidentId, { reasoning_mode: "auto" }), onSuccess: (result) => { setInvestigation(result); toast.push({ title: "Investigation queued", tone: "success" }); } });

  if (me.isPending) return <SkeletonBlock rows={8} />;
  if (me.isError && (!(me.error instanceof ApiError) || !me.error.isUnauthorized)) return <ErrorState error={me.error} onRetry={() => void me.refetch()} title="Customer session unavailable" />;
  if (!authenticated) return <AuthGate />;

  const readiness = status.data?.readiness ?? selectedProject?.readiness;
  const window = reliability.data?.window;
  const diagnosisValue = investigation?.diagnosis;
  const diagnosis = typeof diagnosisValue === "string" ? diagnosisValue : diagnosisValue?.summary;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Customer Applications"
        subtitle="Connect independent applications through authenticated OpenTelemetry and investigate project-scoped reliability evidence."
        meta={<span>Signed in as {me.data.user.email}</span>}
        actions={<><CreateProject workspaceId={me.data.workspaces[0]?.id} onCreated={async (project, secret) => { setSelectedProjectId(project.id); setRevealedSecret(secret ?? null); await queryClient.invalidateQueries({ queryKey: ["customer", "projects"] }); }} /><Button size="sm" variant="ghost" icon={<LogOut className="size-3.5" />} loading={logout.isPending} onClick={() => logout.mutate()}>Sign out</Button></>}
      />

      {(projects.data?.items.length ?? 0) === 0 ? (
        <EmptyState title="Create your first application project" description="A project isolates services, telemetry, incidents, investigations, usage, and ingestion credentials." action={<CreateProject workspaceId={me.data.workspaces[0]?.id} onCreated={async (project, secret) => { setSelectedProjectId(project.id); setRevealedSecret(secret ?? null); await queryClient.invalidateQueries({ queryKey: ["customer", "projects"] }); }} />} />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border-subtle bg-surface p-3">
            <label className="text-xs font-medium text-ink-secondary">Project<select aria-label="Project" className={`${inputClass} ml-2 inline-block w-auto min-w-48`} value={projectId ?? ""} onChange={(e) => { setSelectedProjectId(e.target.value); setInvestigation(null); }}>{projects.data?.items.map((project) => <option key={project.id} value={project.id}>{project.name} · {project.default_environment}</option>)}</select></label>
            <StatusPill status={readiness ?? "waiting_for_telemetry"} />
            <span className="ml-auto font-mono text-[11px] text-ink-muted">{projectId}</span>
          </div>
          {revealedSecret && <SecretBanner secret={revealedSecret} onDismiss={() => setRevealedSecret(null)} />}
          <div className="flex gap-1 overflow-x-auto border-b border-border-subtle">
            {(["overview", "setup", "telemetry", "incidents", "keys"] as PortalTab[]).map((item) => <button key={item} type="button" onClick={() => setTab(item)} className={`border-b-2 px-3 py-2 text-xs font-medium ${tab === item ? "border-brand text-ink-primary" : "border-transparent text-ink-secondary hover:text-ink-primary"}`}>{formatHumanLabel(item)}</button>)}
          </div>

          {tab === "overview" && (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
                <MetricCard label="Connection" value={formatHumanLabel(readiness)} tone={readinessTone(readiness)} hint={status.data?.last_received_at ? formatRelativeAge(status.data.last_received_at) : "No accepted signals"} />
                <MetricCard label="Services" value={services.data?.items.length ?? "…"} hint="Project scoped" />
                <MetricCard label="Requests / 60m" value={window?.total_requests ?? "…"} />
                <MetricCard label="Availability" value={formatPct(window?.availability)} tone={(window?.availability ?? 1) < (reliability.data?.slo_target ?? 0) ? "danger" : "success"} />
                <MetricCard label="Error rate" value={formatPct(window?.error_rate)} tone={(window?.failed_requests ?? 0) > 0 ? "warning" : "success"} />
                <MetricCard label="p95 latency" value={formatMs(reliability.data?.latency.p95_ms)} hint={`Burn ${formatBurn(window?.burn_rate)}`} />
              </div>
              {status.isError && <ErrorState error={status.error} onRetry={() => void status.refetch()} title="Integration status unavailable" />}
              <div className="grid gap-4 lg:grid-cols-2">
                <Panel title="Accepted signals" subtitle="Derived from persisted and retrievable telemetry, never key existence.">
                  <div className="grid grid-cols-3 gap-2">{(["metrics", "logs", "traces"] as const).map((signal) => { const received = signalReceived(status.data?.signals[signal]); return <div key={signal} className="rounded-md border border-border-subtle bg-surface-elevated p-3"><div className="flex items-center gap-2"><span className={`size-2 rounded-full ${received ? "bg-tone-success" : "bg-ink-muted"}`} /><span className="text-xs font-medium text-ink-primary">{signal}</span></div><div className="mt-1 text-[11px] text-ink-secondary">{received ? "Recently received" : "Waiting"}</div></div>; })}</div>
                </Panel>
                <Panel title="Discovered services" subtitle="Canonical identities remain project and environment scoped.">
                  {(services.data?.items.length ?? 0) === 0 ? <EmptyState title="No services discovered" description="Send telemetry with a service.name resource attribute." /> : <div className="space-y-2">{services.data?.items.map((service) => <div key={service.id} className="flex items-center justify-between gap-3 rounded-md border border-border-subtle px-3 py-2"><div><div className="text-xs font-medium text-ink-primary">{service.logical_name ?? service.service_name}</div><div className="font-mono text-[10px] text-ink-muted">{service.canonical_service_id ?? service.id}</div></div><span className="text-[11px] text-ink-secondary">{formatRelativeAge(service.last_seen_at)}</span></div>)}</div>}
                </Panel>
              </div>
              {errors.data && errors.data.items.length > 0 && <Panel title="Recent application errors" subtitle="Sanitized, grouped exceptions from this project only."><div className="space-y-2">{errors.data.items.slice(0, 5).map((error) => <div key={error.id} className="rounded-md border border-border-subtle p-3"><div className="flex justify-between gap-2"><span className="text-xs font-medium text-ink-primary">{error.exception_type}</span><span className="text-[11px] text-ink-secondary">{error.occurrence_count} occurrences</span></div><p className="mt-1 text-xs text-ink-secondary">{error.message}</p></div>)}</div></Panel>}
            </div>
          )}
          {tab === "setup" && selectedProject && <SetupPanel project={selectedProject} endpoint={status.data?.otlp_endpoint ?? "http://localhost:8000"} secret={revealedSecret} />}
          {tab === "telemetry" && <div className="space-y-3"><div className="flex gap-2">{(["metrics", "logs", "traces"] as ProjectTelemetrySignal[]).map((signal) => <Button key={signal} size="sm" variant={telemetrySignal === signal ? "primary" : "secondary"} onClick={() => setTelemetrySignal(signal)}>{signal}</Button>)}<Button className="ml-auto" size="sm" variant="ghost" icon={<RefreshCw className="size-3.5" />} onClick={() => void telemetry.refetch()}>Refresh</Button></div><Panel title={`${formatHumanLabel(telemetrySignal)} explorer`} subtitle="Read-only, server-constrained project query.">{telemetry.isPending ? <SkeletonBlock rows={5} /> : telemetry.isError ? <ErrorState error={telemetry.error} onRetry={() => void telemetry.refetch()} /> : telemetry.data.items.length === 0 ? <EmptyState title={`No ${telemetrySignal} found`} description="The backend returned no retrievable items in the current scope." /> : <div className="max-h-[520px] space-y-2 overflow-auto">{telemetry.data.items.map((item, index) => <pre key={String(item.id ?? item.trace_id ?? index)} className="overflow-x-auto rounded-md border border-border-subtle bg-canvas p-3 text-[11px] text-ink-secondary">{JSON.stringify(item, null, 2)}</pre>)}</div>}</Panel></div>}
          {tab === "incidents" && <div className="grid gap-4 lg:grid-cols-[1fr_1fr]"><Panel title="Project incidents" subtitle="Only incidents authorized for this project can be investigated.">{incidents.isPending ? <SkeletonBlock rows={4} /> : (incidents.data?.items.length ?? 0) === 0 ? <EmptyState title="No customer incidents" description="Monitoring will create deduplicated incidents when supported conditions are met." /> : <div className="space-y-2">{incidents.data?.items.map((incident) => <div key={incident.id} className="rounded-md border border-border-subtle p-3"><div className="flex flex-wrap items-center gap-2"><StatusPill status={incident.severity} /><StatusPill status={incident.status} /><span className="ml-auto text-[11px] text-ink-secondary">{formatBst(incident.detected_at)}</span></div><p className="mt-2 text-xs font-medium text-ink-primary">{incident.condition}</p><p className="mt-1 text-xs text-ink-secondary">{incident.service_name ?? incident.service}</p><Button className="mt-3" size="sm" variant="primary" icon={<Search className="size-3.5" />} loading={investigate.isPending && investigate.variables === incident.id} onClick={() => investigate.mutate(incident.id)}>Investigate with AI</Button></div>)}</div>}</Panel><Panel title="Investigation result" subtitle="Provider output is validated and scoped before persistence.">{investigate.isError ? <ErrorState error={investigate.error} title="Investigation failed" /> : !investigation ? <EmptyState title="Select an incident" description="The existing bounded agent will diagnose supported evidence or explicitly abstain." /> : <div className="space-y-3"><div className="rounded-md border border-border-subtle bg-surface-elevated p-3"><div className="text-[11px] uppercase tracking-wide text-ink-muted">Diagnosis</div><p className="mt-1 text-sm text-ink-primary">{diagnosis}</p></div><div><div className="text-xs font-semibold text-ink-primary">Recommendations</div><ul className="mt-2 space-y-2">{investigation.recommendations.map((recommendation, index) => <li key={index} className="rounded-md border border-border-subtle p-3 text-xs text-ink-secondary">{typeof recommendation === "string" ? recommendation : recommendation.action ?? recommendation.description ?? recommendation.title}</li>)}</ul></div><div className="text-[11px] text-ink-secondary">Investigation {investigation.investigation.id} · {investigation.investigation.reasoning_mode ?? investigation.investigation.mode ?? "validated runtime"}</div></div>}</Panel></div>}
          {tab === "keys" && <Panel title="Ingestion keys" subtitle="Secrets are hashed at rest and grant telemetry:ingest only." aside={<Button size="sm" icon={<KeyRound className="size-3.5" />} loading={createKey.isPending} onClick={() => createKey.mutate()}>Create key</Button>}>{keys.isPending ? <SkeletonBlock rows={3} /> : (keys.data?.items.length ?? 0) === 0 ? <EmptyState title="No active keys" description="Create a key to connect an application." /> : <div className="space-y-2">{keys.data?.items.map((key) => <div key={key.id} className="flex flex-wrap items-center gap-3 rounded-md border border-border-subtle p-3"><div className="rounded-md bg-surface-secondary p-2"><KeyRound className="size-4 text-ink-secondary" /></div><div className="min-w-0 flex-1"><div className="text-xs font-medium text-ink-primary">{key.name}</div><div className="font-mono text-[11px] text-ink-muted">{key.key_prefix}•••••• · {key.environment}</div></div><div className="text-right text-[11px] text-ink-secondary">{key.last_used_at ? `Used ${formatRelativeAge(key.last_used_at)}` : "Never used"}</div>{key.revoked_at ? <StatusPill status="revoked" /> : <Button size="sm" variant="danger" loading={revokeKey.isPending && revokeKey.variables === key.id} onClick={() => revokeKey.mutate(key.id)}>Revoke</Button>}</div>)}</div>}</Panel>}
        </>
      )}
    </div>
  );
}
