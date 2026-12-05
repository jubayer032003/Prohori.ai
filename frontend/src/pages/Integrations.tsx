import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Check,
  Clipboard,
  KeyRound,
  Plug,
  Plus,
  RefreshCw,
  ShieldCheck,
  Terminal,
  X,
} from "lucide-react";
import { integrationsApi } from "../api/integrations";
import { Button } from "../components/ui/Button";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import type { NavKey } from "../layouts/nav";
import { formatBstShort, formatHumanLabel, formatPct, formatRelativeAge } from "../lib/format";
import type {
  ConnectedApplication,
  IntegrationConnectionStatus,
  IntegrationSdkConfig,
  IntegrationType,
  ObservedRecoveryResult,
} from "../types/integrations";

const inputClass =
  "w-full rounded-md border border-border-subtle bg-canvas px-3 py-2 text-sm text-ink-primary outline-none transition focus:border-brand";

function statusTone(status: IntegrationConnectionStatus | undefined) {
  if (status === "connected") return "success" as const;
  if (status === "partially_connected" || status === "stale") return "warning" as const;
  if (status === "disabled") return "danger" as const;
  return "neutral" as const;
}

function statusLabel(status: IntegrationConnectionStatus | undefined): string {
  if (!status) return "Waiting for telemetry";
  const map: Record<IntegrationConnectionStatus, string> = {
    waiting_for_telemetry: "Waiting for telemetry",
    connected: "Connected",
    partially_connected: "Partially connected",
    stale: "Stale",
    disabled: "Disabled",
  };
  return map[status] ?? formatHumanLabel(status);
}

function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  async function handleCopy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }
  return (
    <Button
      size="sm"
      variant="secondary"
      icon={copied ? <Check className="size-3.5" /> : <Clipboard className="size-3.5" />}
      onClick={() => void handleCopy()}
    >
      {copied ? "Copied" : label}
    </Button>
  );
}

function ConnectDialog({
  open,
  token,
  onClose,
  onConnected,
}: {
  open: boolean;
  token: string;
  onClose: () => void;
  onConnected: (app: ConnectedApplication, secret: string, sdk: IntegrationSdkConfig) => void;
}) {
  const [name, setName] = useState("");
  const [serviceName, setServiceName] = useState("");
  const [environment, setEnvironment] = useState("development");
  const [integrationType, setIntegrationType] = useState<IntegrationType>("nodejs");

  const mutation = useMutation({
    mutationFn: () =>
      integrationsApi.connect(
        {
          name: name.trim(),
          service_name: serviceName.trim(),
          environment,
          integration_type: integrationType,
        },
        token,
      ),
    onSuccess: (result) => {
      onConnected(result.application, result.secret, result.sdk_config);
      setName("");
      setServiceName("");
      onClose();
    },
  });

  if (!open) return null;

  function submit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate();
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Connect Application"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
    >
      <div className="w-full max-w-lg rounded-xl border border-border-subtle bg-surface p-5 shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-border-subtle pb-3">
          <div>
            <h2 className="text-base font-semibold text-ink-primary">Connect Application</h2>
            <p className="mt-0.5 text-xs text-ink-secondary">
              Register an external service to generate a scoped OTLP ingestion API key.
            </p>
          </div>
          <button
            type="button"
            aria-label="Close dialog"
            onClick={onClose}
            className="rounded p-1 text-ink-muted hover:bg-surface-elevated hover:text-ink-primary"
          >
            <X className="size-4" />
          </button>
        </div>

        <form className="mt-4 space-y-3" onSubmit={submit}>
          <label className="block text-xs font-medium text-ink-secondary">
            Application name
            <input
              autoFocus
              required
              className={`${inputClass} mt-1`}
              placeholder="DemoShop"
              value={name}
              onChange={(e) => {
                const next = e.target.value;
                setName(next);
                if (!serviceName) {
                  setServiceName(
                    next
                      .trim()
                      .toLowerCase()
                      .replace(/[^a-z0-9_-]+/g, "-")
                      .replace(/^-|-$/g, ""),
                  );
                }
              }}
            />
          </label>
          <label className="block text-xs font-medium text-ink-secondary">
            Service name (<code>OTEL_SERVICE_NAME</code>)
            <input
              required
              pattern="[a-zA-Z0-9_.:-]+"
              className={`${inputClass} mt-1 font-mono`}
              placeholder="demoshop-api"
              value={serviceName}
              onChange={(e) => setServiceName(e.target.value)}
            />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs font-medium text-ink-secondary">
              Environment
              <select
                className={`${inputClass} mt-1`}
                value={environment}
                onChange={(e) => setEnvironment(e.target.value)}
              >
                <option value="development">development</option>
                <option value="staging">staging</option>
                <option value="production">production</option>
              </select>
            </label>
            <label className="block text-xs font-medium text-ink-secondary">
              Integration type
              <select
                className={`${inputClass} mt-1`}
                value={integrationType}
                onChange={(e) => setIntegrationType(e.target.value as IntegrationType)}
              >
                <option value="nodejs">Node.js / Express</option>
                <option value="generic-otlp">Generic OpenTelemetry</option>
                <option value="python">Python (FastAPI / Uvicorn)</option>
              </select>
            </label>
          </div>
          {!token && (
            <p className="rounded border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-tone-warning">
              Paste your local operator token above before submitting.
            </p>
          )}
          {mutation.isError && <ErrorState error={mutation.error} title="Connection failed" />}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" size="sm" onClick={onClose}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              loading={mutation.isPending}
              disabled={!token}
            >
              Generate Key &amp; Connect
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function Integrations({
  onNavigate,
  onOpenReliability,
  onOpenEvidence,
}: {
  onNavigate: (nav: NavKey) => void;
  onOpenReliability: (serviceId: string) => void;
  onOpenEvidence: (serviceId: string) => void;
}) {
  const { token } = useOperatorAuth();
  const queryClient = useQueryClient();
  const toast = useToast();

  const [dialogOpen, setDialogOpen] = useState(false);
  const [selectedAppId, setSelectedAppId] = useState<string | null>(null);
  const [revealedSecret, setRevealedSecret] = useState<{ appId: string; secret: string } | null>(
    null,
  );
  const [recoveryResult, setRecoveryResult] = useState<ObservedRecoveryResult | null>(null);

  const listQuery = useQuery({
    queryKey: ["integrations"],
    queryFn: ({ signal }) => integrationsApi.list(signal),
    refetchInterval: 8_000,
  });

  useEffect(() => {
    const items = listQuery.data?.items ?? [];
    if (!selectedAppId && items[0]) setSelectedAppId(items[0].id);
    if (selectedAppId && !items.some((i) => i.id === selectedAppId)) {
      setSelectedAppId(items[0]?.id ?? null);
    }
  }, [listQuery.data, selectedAppId]);

  const selectedApp = useMemo(
    () => (listQuery.data?.items ?? []).find((item) => item.id === selectedAppId) ?? null,
    [listQuery.data, selectedAppId],
  );

  const detailQuery = useQuery({
    queryKey: ["integration-detail", selectedApp?.id],
    queryFn: ({ signal }) => integrationsApi.get(selectedApp!.id, signal),
    enabled: Boolean(selectedApp?.id),
    refetchInterval: 10_000,
  });

  const activeSecret =
    revealedSecret && selectedApp && revealedSecret.appId === selectedApp.id
      ? revealedSecret.secret
      : null;

  const createKey = useMutation({
    mutationFn: (appId: string) => integrationsApi.createKey(appId, "Ingestion key", token),
    onSuccess: async (res, appId) => {
      setRevealedSecret({ appId, secret: res.secret });
      await queryClient.invalidateQueries({ queryKey: ["integrations"] });
      await queryClient.invalidateQueries({ queryKey: ["integration-detail", appId] });
      toast.push({ title: "New ingestion key generated", tone: "success" });
    },
  });

  const revokeKey = useMutation({
    mutationFn: ({ appId, keyId }: { appId: string; keyId: string }) =>
      integrationsApi.revokeKey(appId, keyId, token),
    onSuccess: async (_, vars) => {
      await queryClient.invalidateQueries({ queryKey: ["integrations"] });
      await queryClient.invalidateQueries({ queryKey: ["integration-detail", vars.appId] });
      toast.push({ title: "Ingestion key revoked", tone: "success" });
    },
  });

  const regenerateKey = useMutation({
    mutationFn: ({ appId, keyId }: { appId: string; keyId: string }) =>
      integrationsApi.regenerateKey(appId, keyId, token),
    onSuccess: async (res, vars) => {
      setRevealedSecret({ appId: vars.appId, secret: res.secret });
      await queryClient.invalidateQueries({ queryKey: ["integrations"] });
      await queryClient.invalidateQueries({ queryKey: ["integration-detail", vars.appId] });
      toast.push({ title: "Ingestion key regenerated", tone: "success" });
    },
  });

  const toggleEnabled = useMutation({
    mutationFn: ({ appId, disable }: { appId: string; disable: boolean }) =>
      disable ? integrationsApi.disable(appId, token) : integrationsApi.enable(appId, token),
    onSuccess: async (_, vars) => {
      await queryClient.invalidateQueries({ queryKey: ["integrations"] });
      await queryClient.invalidateQueries({ queryKey: ["integration-detail", vars.appId] });
      toast.push({
        title: vars.disable ? "Integration disabled" : "Integration enabled",
        tone: "info",
      });
    },
  });

  const verifyRecovery = useMutation({
    mutationFn: (appId: string) => integrationsApi.verifyRecovery(appId, token),
    onSuccess: (res) => {
      setRecoveryResult(res);
      toast.push({
        title: res.symptoms_recovered ? "Observed recovery verified" : "Recovery check recorded",
        tone: res.symptoms_recovered ? "success" : "info",
      });
    },
  });

  const baseEndpoint =
    detailQuery.data?.sdk_config.base_endpoint ??
    listQuery.data?.ingestion_endpoint ??
    "http://localhost:8000";

  const effectiveSnippet = useMemo(() => {
    const raw = detailQuery.data?.sdk_config.snippet ?? "";
    if (!activeSecret || !raw) return raw;
    return raw.replaceAll("<PROHORI_API_KEY>", activeSecret);
  }, [detailQuery.data, activeSecret]);

  const envBlock = useMemo(() => {
    if (!selectedApp) return "";
    const keyVal = activeSecret ?? "<PROHORI_API_KEY>";
    return [
      `PROHORI_OTLP_ENDPOINT=${baseEndpoint}`,
      `PROHORI_API_KEY=${keyVal}`,
      `OTEL_SERVICE_NAME=${selectedApp.service_name}`,
      `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`,
      `OTEL_EXPORTER_OTLP_HEADERS=Authorization=Bearer ${keyVal}`,
    ].join("\n");
  }, [selectedApp, baseEndpoint, activeSecret]);

  const serviceRef = selectedApp?.canonical_service_id ?? selectedApp?.expected_service_id ?? "";

  return (
    <div className="space-y-5">
      <PageHeader
        title="Connected Applications"
        subtitle="Connect independent OpenTelemetry applications to PROHORI.AI's existing Collector, Prometheus, Loki, Tempo, SLO, and AI investigation pipeline."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="ghost"
              icon={<RefreshCw className="size-3.5" />}
              onClick={() => void listQuery.refetch()}
            >
              Refresh
            </Button>
            <Button
              size="md"
              variant="primary"
              icon={<Plus className="size-4" />}
              onClick={() => setDialogOpen(true)}
            >
              Connect Application
            </Button>
          </div>
        }
      />

      <OperatorTokenBar compact />

      <ConnectDialog
        open={dialogOpen}
        token={token}
        onClose={() => setDialogOpen(false)}
        onConnected={async (app, secret) => {
          setSelectedAppId(app.id);
          setRevealedSecret({ appId: app.id, secret });
          setRecoveryResult(null);
          await queryClient.invalidateQueries({ queryKey: ["integrations"] });
          await queryClient.invalidateQueries({ queryKey: ["services"] });
          toast.push({ title: `Connected ${app.name}`, tone: "success" });
        }}
      />

      {listQuery.isPending ? (
        <SkeletonBlock rows={6} />
      ) : listQuery.isError ? (
        <ErrorState
          error={listQuery.error}
          onRetry={() => void listQuery.refetch()}
          title="Unable to load connected applications"
        />
      ) : (listQuery.data?.items.length ?? 0) === 0 ? (
        <EmptyState
          title="No connected applications yet"
          description="Click Connect Application to register an external service such as DemoShop, generate an ingestion API key, and receive its OTLP configuration."
          action={
            <Button
              variant="primary"
              size="sm"
              icon={<Plug className="size-3.5" />}
              onClick={() => setDialogOpen(true)}
            >
              Connect Application
            </Button>
          }
        />
      ) : (
        <div className="grid gap-5 xl:grid-cols-12">
          {/* Left: Application Registry List */}
          <Panel
            className="xl:col-span-4"
            title={`Registered Applications (${listQuery.data.items.length})`}
            subtitle="Status is derived strictly from actual received and persisted telemetry."
          >
            <div className="space-y-2">
              {listQuery.data.items.map((app) => {
                const selected = app.id === selectedApp?.id;
                const primaryKey = app.keys[0];
                return (
                  <button
                    key={app.id}
                    type="button"
                    onClick={() => {
                      setSelectedAppId(app.id);
                      setRecoveryResult(null);
                    }}
                    className={`w-full rounded-lg border p-3 text-left transition ${
                      selected
                        ? "border-brand bg-brand-soft/30"
                        : "border-border-subtle bg-surface-elevated hover:border-border-strong"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-semibold text-ink-primary">
                        {app.name}
                      </span>
                      <StatusPill status={statusLabel(app.status)} tone={statusTone(app.status)} />
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 font-mono text-[11px] text-ink-secondary">
                      <span>{app.service_name}</span>
                      <span>· {app.environment}</span>
                      {primaryKey && <span>· {primaryKey.key_prefix}••••</span>}
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5 text-[10px]">
                      <span
                        className={`rounded px-1.5 py-0.5 ${app.metrics_received ? "bg-emerald-500/15 text-tone-success" : "bg-surface-secondary text-ink-muted"}`}
                      >
                        Metrics {app.metrics_received ? "received" : "waiting"}
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 ${app.logs_received ? "bg-emerald-500/15 text-tone-success" : "bg-surface-secondary text-ink-muted"}`}
                      >
                        Logs {app.logs_received ? "received" : "waiting"}
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 ${app.traces_received ? "bg-emerald-500/15 text-tone-success" : "bg-surface-secondary text-ink-muted"}`}
                      >
                        Traces {app.traces_received ? "received" : "waiting"}
                      </span>
                    </div>
                    <div className="mt-1.5 text-[10px] text-ink-muted">
                      {app.last_seen_at
                        ? `Last seen ${formatRelativeAge(app.last_seen_at)}`
                        : "Waiting for telemetry"}
                    </div>
                  </button>
                );
              })}
            </div>
          </Panel>

          {/* Right: Selected Application Details */}
          {selectedApp && (
            <div className="space-y-4 xl:col-span-8">
              {activeSecret && (
                <div
                  role="status"
                  className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-ink-primary">
                        Save your ingestion API key now
                      </p>
                      <p className="mt-0.5 text-xs text-ink-secondary">
                        Displayed once at creation. Grants telemetry ingestion for{" "}
                        <strong>{selectedApp.name}</strong> only—never operator or remediation access.
                      </p>
                    </div>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => setRevealedSecret(null)}
                    >
                      Dismiss
                    </Button>
                  </div>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <code className="min-w-0 flex-1 overflow-x-auto rounded border border-border-subtle bg-canvas px-3 py-2 font-mono text-xs text-ink-primary">
                      {activeSecret}
                    </code>
                    <CopyButton text={activeSecret} label="Copy Key" />
                  </div>
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <MetricCard
                  label="Connection Health"
                  value={statusLabel(selectedApp.status)}
                  tone={statusTone(selectedApp.status)}
                  hint={
                    selectedApp.last_seen_at
                      ? `Last seen ${formatRelativeAge(selectedApp.last_seen_at)}`
                      : "Waiting for telemetry"
                  }
                />
                <MetricCard
                  label="Discovered Service"
                  value={selectedApp.service_name}
                  hint={selectedApp.canonical_service_id ?? "Pending first export"}
                />
                <MetricCard
                  label="First Seen (BST)"
                  value={selectedApp.first_seen_at ? formatBstShort(selectedApp.first_seen_at) : "—"}
                  hint={`Env: ${selectedApp.environment}`}
                />
                <MetricCard
                  label="Signals Received"
                  value={`${Number(selectedApp.metrics_received) + Number(selectedApp.logs_received) + Number(selectedApp.traces_received)} / 3`}
                  tone={
                    selectedApp.metrics_received &&
                    selectedApp.logs_received &&
                    selectedApp.traces_received
                      ? "success"
                      : "neutral"
                  }
                  hint={[
                    selectedApp.metrics_received ? "Metrics" : null,
                    selectedApp.logs_received ? "Logs" : null,
                    selectedApp.traces_received ? "Traces" : null,
                  ]
                    .filter(Boolean)
                    .join(", ") || "None yet"}
                />
              </div>

              <Panel
                title="Telemetry Signal Readiness & Navigation"
                subtitle="Open this discovered service directly in existing PROHORI.AI monitoring and evidence views."
                aside={
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={!selectedApp.canonical_service_id}
                      onClick={() => onOpenReliability(serviceRef)}
                    >
                      Open Reliability
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={!selectedApp.canonical_service_id}
                      onClick={() => onOpenEvidence(serviceRef)}
                    >
                      Evidence Explorer
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => onNavigate("incidents")}
                    >
                      Incidents
                    </Button>
                  </div>
                }
              >
                <div className="grid gap-3 sm:grid-cols-3">
                  {(["metrics", "logs", "traces"] as const).map((sig) => {
                    const info = selectedApp.signals[sig];
                    return (
                      <div
                        key={sig}
                        className="rounded-md border border-border-subtle bg-surface-elevated p-3 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold capitalize text-ink-primary">{sig}</span>
                          <StatusPill
                            status={info.received ? `${sig} received` : "waiting"}
                            tone={info.received ? "success" : "neutral"}
                          />
                        </div>
                        <div className="mt-2 font-mono text-[11px] text-ink-secondary">
                          {info.received
                            ? `${info.count} accepted · ${formatRelativeAge(info.last_seen_at)}`
                            : "No payloads accepted yet"}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </Panel>

              <Panel
                title="OTLP Ingestion Endpoint & SDK Configuration"
                subtitle={`Protocol: http/protobuf · Integration type: ${selectedApp.integration_type}`}
                aside={<CopyButton text={envBlock} label="Copy Env Config" />}
              >
                <div className="space-y-3">
                  <div className="grid gap-2 text-xs sm:grid-cols-3">
                    {(["metrics", "logs", "traces"] as const).map((sig) => (
                      <div
                        key={sig}
                        className="rounded border border-border-subtle bg-canvas px-3 py-2 font-mono text-[11px] text-ink-secondary"
                      >
                        <div className="text-[10px] uppercase text-ink-muted">/v1/{sig}</div>
                        <div className="truncate text-ink-primary">{`${baseEndpoint}/v1/${sig}`}</div>
                      </div>
                    ))}
                  </div>
                  <div>
                    <div className="mb-1 flex items-center justify-between text-xs text-ink-secondary">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <Terminal className="size-3.5" /> Environment variables
                      </span>
                    </div>
                    <pre className="overflow-x-auto rounded-md border border-border-subtle bg-canvas p-3 font-mono text-xs leading-6 text-ink-primary">
                      {envBlock}
                    </pre>
                  </div>
                  {effectiveSnippet && (
                    <div>
                      <div className="mb-1 flex items-center justify-between text-xs text-ink-secondary">
                        <span className="font-medium">Quick start ({selectedApp.integration_type})</span>
                        <CopyButton text={effectiveSnippet} label="Copy Command" />
                      </div>
                      <pre className="overflow-x-auto rounded-md border border-border-subtle bg-canvas p-3 font-mono text-xs leading-6 text-ink-primary">
                        {effectiveSnippet}
                      </pre>
                    </div>
                  )}
                </div>
              </Panel>

              <Panel
                title="Ingestion API Keys & Lifecycle"
                subtitle="Keys are hashed with SHA-256 at rest and authorize telemetry submission only."
                aside={
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      icon={<KeyRound className="size-3.5" />}
                      disabled={!token}
                      loading={createKey.isPending}
                      onClick={() => createKey.mutate(selectedApp.id)}
                    >
                      Generate Key
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      icon={<ShieldCheck className="size-3.5" />}
                      disabled={!token || !selectedApp.canonical_service_id}
                      loading={verifyRecovery.isPending}
                      onClick={() => verifyRecovery.mutate(selectedApp.id)}
                    >
                      Verify Observed Recovery
                    </Button>
                    <Button
                      size="sm"
                      variant={selectedApp.disabled_at ? "primary" : "ghost"}
                      disabled={!token}
                      loading={toggleEnabled.isPending}
                      onClick={() =>
                        toggleEnabled.mutate({
                          appId: selectedApp.id,
                          disable: !selectedApp.disabled_at,
                        })
                      }
                    >
                      {selectedApp.disabled_at ? "Enable" : "Disable"}
                    </Button>
                  </div>
                }
              >
                <div className="space-y-2">
                  {selectedApp.keys.map((key) => (
                    <div
                      key={key.id}
                      className="flex flex-wrap items-center gap-3 rounded-md border border-border-subtle bg-surface-elevated p-3 text-xs"
                    >
                      <KeyRound className="size-4 text-ink-secondary" />
                      <div className="min-w-0 flex-1">
                        <div className="font-medium text-ink-primary">{key.name}</div>
                        <div className="font-mono text-[11px] text-ink-muted">
                          {key.key_prefix}•••••••• · {key.scope}
                        </div>
                      </div>
                      <div className="text-right text-[11px] text-ink-secondary">
                        {key.last_used_at
                          ? `Used ${formatRelativeAge(key.last_used_at)}`
                          : "Never used"}
                      </div>
                      {key.revoked_at ? (
                        <StatusPill status="revoked" tone="danger" />
                      ) : (
                        <div className="flex gap-1.5">
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={!token}
                            loading={regenerateKey.isPending}
                            onClick={() =>
                              regenerateKey.mutate({ appId: selectedApp.id, keyId: key.id })
                            }
                          >
                            Regenerate
                          </Button>
                          <Button
                            size="sm"
                            variant="danger"
                            disabled={!token}
                            loading={revokeKey.isPending}
                            onClick={() =>
                              revokeKey.mutate({ appId: selectedApp.id, keyId: key.id })
                            }
                          >
                            Revoke
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                {recoveryResult && (
                  <div className="mt-4 rounded-lg border border-border-subtle bg-canvas p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 font-semibold text-ink-primary">
                        <Activity className="size-4 text-brand" /> Observed Recovery Verification
                      </span>
                      <StatusPill
                        status={
                          recoveryResult.symptoms_recovered ? "symptoms_recovered" : "monitoring"
                        }
                        tone={recoveryResult.symptoms_recovered ? "success" : "warning"}
                      />
                    </div>
                    <div className="mt-2 grid gap-2 font-mono text-[11px] text-ink-secondary sm:grid-cols-4">
                      <span>Window: {recoveryResult.window_state}</span>
                      <span>Eligible: {recoveryResult.eligible_requests}</span>
                      <span>Failed: {recoveryResult.failed_requests}</span>
                      <span>SLI: {formatPct(recoveryResult.sli, 3)}</span>
                    </div>
                  </div>
                )}
              </Panel>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
