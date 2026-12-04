import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Moon, OctagonAlert, ShieldOff, Sun } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { Panel } from "../components/ui/Panel";
import { ErrorState, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { OperatorTokenBar } from "../context/OperatorAuth";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { useTheme } from "../context/useTheme";
import { formatBst } from "../lib/format";
import type { Autonomy } from "../types/agent";

export function Settings() {
  const { token } = useOperatorAuth();
  const { theme, setTheme } = useTheme();
  const toast = useToast();
  const queryClient = useQueryClient();

  const agentStatus = useQuery({
    queryKey: ["agent-status"],
    queryFn: api.agentStatus,
    refetchInterval: 6000,
  });
  const readiness = useQuery({
    queryKey: ["scenario-lab-readiness"],
    queryFn: api.scenarioLabReadiness,
    refetchInterval: 10000,
  });
  const slo = useQuery({ queryKey: ["slo"], queryFn: api.slo });
  const monitoring = useQuery({ queryKey: ["monitoring"], queryFn: api.monitoring });

  const updateControls = useMutation({
    mutationFn: ({
      path,
      autonomy,
    }: {
      path: "autonomy" | "kill-switch/activate" | "kill-switch/deactivate";
      autonomy?: Autonomy;
    }) =>
      api.agentControls(
        path,
        {
          version: agentStatus.data!.controls.version,
          ...(autonomy ? { autonomy } : {}),
        },
        token,
      ),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ["agent-status"] });
      void queryClient.invalidateQueries({ queryKey: ["scenario-lab-readiness"] });
      toast.push({
        title: "Controls updated",
        detail: `Autonomy: ${updated.effective_autonomy} · Stopped: ${String(updated.stopped)}`,
        tone: "success",
      });
    },
  });

  const controls = agentStatus.data?.controls;
  const provider = agentStatus.data?.providers;
  const rd = readiness.data;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Settings & Governance Controls"
        subtitle="Appearance preferences, development operator session, global autonomy policy (L0–L3), read-only reasoning provider inventory, and SLO policy defaults."
      />

      {/* Appearance & Environment */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Panel dense title="Appearance & Theme" subtitle="Persisted locally in your browser.">
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
            <span className="text-ink-secondary">
              Active color palette: <strong className="text-ink-primary">{theme === "dark" ? "Obsidian Dark" : "Daylight Light"}</strong>
            </span>
            <div className="inline-flex rounded-md border border-border-subtle bg-surface-elevated p-0.5">
              <Button
                size="sm"
                variant={theme === "dark" ? "primary" : "ghost"}
                icon={<Moon className="size-3.5" />}
                onClick={() => setTheme("dark")}
              >
                Dark
              </Button>
              <Button
                size="sm"
                variant={theme === "light" ? "primary" : "ghost"}
                icon={<Sun className="size-3.5" />}
                onClick={() => setTheme("light")}
              >
                Light
              </Button>
            </div>
          </div>
        </Panel>

        <Panel dense title="Environment Profile (Read-Only)" subtitle="API keys and database credentials are never exposed to the browser.">
          {readiness.isPending ? (
            <SkeletonBlock rows={2} />
          ) : rd ? (
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                <div className="text-ink-muted">Environment</div>
                <div className="mt-0.5 font-mono font-semibold text-ink-primary">{rd.environment_label}</div>
              </div>
              <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                <div className="text-ink-muted">Simulator</div>
                <div className="mt-0.5"><StatusPill status={rd.simulator_enabled ? "enabled" : "disabled"} /></div>
              </div>
            </div>
          ) : null}
        </Panel>
      </div>

      {/* Operator Session & Autonomy */}
      <Panel dense title="Operator Authentication & Global Autonomy">
        <div className="space-y-4 text-xs">
          <OperatorTokenBar />
          {controls && (
            <div className="flex flex-wrap items-center gap-3 border-t border-border-subtle pt-3">
              <label className="text-ink-secondary">
                Configured autonomy:
                <select
                  aria-label="Global autonomy"
                  disabled={!token || updateControls.isPending}
                  value={controls.autonomy}
                  onChange={(e) =>
                    updateControls.mutate({
                      path: "autonomy",
                      autonomy: e.target.value as Autonomy,
                    })
                  }
                  className="ml-2 rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
                >
                  <option value="L0">L0 · Observe</option>
                  <option value="L1">L1 · Suggest</option>
                  <option value="L2">L2 · Act with approval</option>
                  <option value="L3">L3 · Act within guardrails</option>
                </select>
              </label>

              <StatusPill status={`Effective: ${controls.effective_autonomy}`} tone={controls.stopped ? "danger" : "info"} />

              <Button
                size="sm"
                variant={controls.stopped ? "primary" : "danger"}
                icon={controls.stopped ? <ShieldOff className="size-3.5" /> : <OctagonAlert className="size-3.5" />}
                disabled={!token || updateControls.isPending}
                onClick={() =>
                  updateControls.mutate({
                    path: controls.stopped ? "kill-switch/deactivate" : "kill-switch/activate",
                  })
                }
              >
                {controls.stopped ? "Release Emergency Stop" : "Activate Emergency Stop"}
              </Button>

              {controls.changed_at && (
                <span className="font-mono text-[11px] text-ink-muted">
                  Updated {formatBst(controls.changed_at)}
                </span>
              )}
            </div>
          )}
          {updateControls.isError && <ErrorState error={updateControls.error} title="Control update failed" />}
        </div>
      </Panel>

      {/* Reasoning Provider & SLO Policy */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Panel dense title="Reasoning Providers (Read-Only Server Config)">
          {!provider ? (
            <SkeletonBlock rows={3} />
          ) : (
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">Primary</div>
                  <div className="mt-1 flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-ink-primary">
                      {provider.primary.provider} / {provider.primary.model ?? "—"}
                    </span>
                    <StatusPill status={provider.primary.status} />
                  </div>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                  <div className="text-ink-muted">Fallback</div>
                  <div className="mt-1 flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-ink-primary">
                      {provider.fallback?.provider ?? "rules"}
                    </span>
                    <StatusPill status={provider.fallback?.status ?? "available"} />
                  </div>
                </div>
              </div>
              {provider.rate_limit && (
                <div className="font-mono text-[11px] text-ink-secondary">
                  Shared Rate Limit: RPM {provider.rate_limit.rpm.used}/{provider.rate_limit.rpm.limit} · TPM{" "}
                  {provider.rate_limit.tpm.used}/{provider.rate_limit.tpm.limit} · RPD{" "}
                  {provider.rate_limit.rpd.used}/{provider.rate_limit.rpd.limit}
                </div>
              )}
            </div>
          )}
        </Panel>

        <Panel dense title="Monitoring & SLO Configuration (Read-Only)">
          {!slo.data ? (
            <SkeletonBlock rows={3} />
          ) : (
            <div className="space-y-2 text-xs text-ink-secondary">
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  Target: <strong className="font-mono text-ink-primary">{(slo.data.target * 100).toFixed(2)}%</strong>
                </div>
                <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                  Budget Window: <strong className="font-mono text-ink-primary">{slo.data.error_budget_window_days}d</strong>
                </div>
              </div>
              <div>Exclusions: {slo.data.exclusions.join(", ")}</div>
              {monitoring.data && (
                <div>
                  Scheduled services ({monitoring.data.scheduled_services.length}):{" "}
                  {monitoring.data.scheduled_services.join(", ") || "None"} · Notifications delivered:{" "}
                  {monitoring.data.notifications.filter((n) => n.status === "delivered").length}
                </div>
              )}
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
