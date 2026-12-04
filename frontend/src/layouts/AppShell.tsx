import { useEffect, useMemo, useState, type PropsWithChildren } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  KeyRound,
  Menu,
  Moon,
  OctagonAlert,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  CheckSquare,
  ChevronRight,
  ShieldOff,
  Sun,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { ProhoriLogo } from "../components/brand/ProhoriLogo";
import { Button } from "../components/ui/Button";
import { CommandPalette } from "../components/ui/CommandPalette";
import { StatusPill } from "../components/ui/StatusPill";
import { useToast } from "../components/ui/toastContext";
import { useOperatorAuth } from "../context/operatorAuthContext";
import { useTheme } from "../context/useTheme";
import { formatRelativeAge } from "../lib/format";
import { cn } from "../lib/utils";
import { NAV_DEFINITIONS, type NavDefinition, type NavKey } from "./nav";

const SIDEBAR_STORAGE = "prohori.ui.sidebarCollapsed";
const GROUPS: Array<NavDefinition["group"]> = ["WORKSPACE", "INTELLIGENCE", "OPERATIONS", "SYSTEM"];

export function AppShell({
  activeNav,
  breadcrumbEntity,
  onNavigate,
  onOpenIncident,
  onOpenTrace,
  children,
}: PropsWithChildren<{
  activeNav: NavKey;
  breadcrumbEntity?: string | null;
  onNavigate: (nav: NavKey) => void;
  onOpenIncident: (incidentId: string) => void;
  onOpenTrace: (traceId: string) => void;
}>) {
  const { token, setToken, clearToken } = useOperatorAuth();
  const { theme, toggleTheme } = useTheme();
  const toast = useToast();
  const queryClient = useQueryClient();

  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE) === "true";
    } catch {
      return false;
    }
  });
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [authPopoverOpen, setAuthPopoverOpen] = useState(false);
  const [tokenDraft, setTokenDraft] = useState("");
  const [confirmEmergency, setConfirmEmergency] = useState(false);

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE, String(collapsed));
    } catch {
      // Ignore storage persistence errors.
    }
  }, [collapsed]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const readiness = useQuery({
    queryKey: ["scenario-lab-readiness"],
    queryFn: api.scenarioLabReadiness,
    refetchInterval: 10000,
    retry: 1,
  });
  const agentStatus = useQuery({
    queryKey: ["agent-status"],
    queryFn: api.agentStatus,
    refetchInterval: 8000,
    retry: 1,
  });
  const incidents = useQuery({
    queryKey: ["incidents"],
    queryFn: api.incidents,
    refetchInterval: 10000,
  });
  const safetyList = useQuery({
    queryKey: ["safety-evaluations"],
    queryFn: api.safetyEvaluations,
    refetchInterval: 12000,
  });
  const agentSessions = useQuery({
    queryKey: ["agent-sessions"],
    queryFn: api.agentSessions,
    refetchInterval: 12000,
  });
  const sagas = useQuery({
    queryKey: ["remediation-sagas"],
    queryFn: api.remediationSagas,
    refetchInterval: 12000,
  });
  const services = useQuery({
    queryKey: ["services"],
    queryFn: api.services,
  });
  const catalog = useQuery({
    queryKey: ["scenario-lab-catalog"],
    queryFn: api.scenarioLabCatalog,
  });

  const killSwitch = useMutation({
    mutationFn: () => {
      const stopped = agentStatus.data!.controls.stopped;
      return api.agentControls(
        stopped ? "kill-switch/deactivate" : "kill-switch/activate",
        { version: agentStatus.data!.controls.version },
        token,
      );
    },
    onSuccess: (updated) => {
      setConfirmEmergency(false);
      void queryClient.invalidateQueries({ queryKey: ["agent-status"] });
      void queryClient.invalidateQueries({ queryKey: ["scenario-lab-readiness"] });
      toast.push({
        title: updated.stopped ? "Emergency Stop Activated" : "Emergency Stop Released",
        detail: `Effective autonomy is ${updated.effective_autonomy}`,
        tone: updated.stopped ? "error" : "success",
      });
    },
    onError: (err) => {
      setConfirmEmergency(false);
      toast.push({
        title: "Emergency control failed",
        detail: err instanceof Error ? err.message : "Backend refused request",
        tone: "error",
      });
    },
  });

  const rd = readiness.data;
  const ctrl = agentStatus.data?.controls;
  const prov = agentStatus.data?.providers.primary;
  const healthOk = Boolean(rd?.backend_ready && rd?.worker.status === "healthy");
  const healthLabel = readiness.isError
    ? "Unavailable"
    : !rd
      ? "Checking"
      : healthOk
        ? "Healthy"
        : "Degraded";

  const activeIncidentsCount = useMemo(
    () =>
      (incidents.data ?? []).filter(
        (inc) => !["RESOLVED", "ESCALATED", "CLOSED"].includes(inc.status ?? ""),
      ).length,
    [incidents.data],
  );

  const pendingApprovalsCount = useMemo(() => {
    const safetyPending = (safetyList.data ?? []).filter(
      (ev) => ev.approval?.status === "pending",
    ).length;
    const checkpointsPending = (agentSessions.data ?? []).filter(
      (s) => s.checkpoint?.status === "pending",
    ).length;
    const sagaPending = (sagas.data ?? []).filter(
      (s) => s.status === "waiting_for_review" || s.status === "verified",
    ).length;
    return safetyPending + checkpointsPending + sagaPending;
  }, [safetyList.data, agentSessions.data, sagas.data]);

  const activeNavDef = NAV_DEFINITIONS.find((d) => d.key === activeNav) ?? NAV_DEFINITIONS[0]!;

  const handleEmergencyClick = () => {
    if (!ctrl || !token) return;
    if (!ctrl.stopped) {
      setConfirmEmergency(true);
    } else {
      killSwitch.mutate();
    }
  };

  const renderSidebarBody = (isMobile = false) => (
    <div className="flex h-full flex-col bg-surface text-ink-secondary">
      <div className="flex items-center justify-between border-b border-border-subtle px-3.5 py-3.5">
        <button
          type="button"
          onClick={() => {
            onNavigate("overview");
            if (isMobile) setMobileOpen(false);
          }}
          className="min-w-0 text-left"
        >
          <ProhoriLogo variant="sidebar" collapsed={!isMobile && collapsed} />
        </button>
        {isMobile ? (
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
            className="rounded-md p-1.5 text-ink-secondary hover:bg-surface-secondary hover:text-ink-primary"
          >
            <X className="size-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-md p-1.5 text-ink-muted hover:bg-surface-secondary hover:text-ink-primary"
          >
            {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
          </button>
        )}
      </div>

      <nav className="flex-1 space-y-4 overflow-y-auto px-2.5 py-3" aria-label="Main navigation">
        {GROUPS.map((group) => {
          const groupItems = NAV_DEFINITIONS.filter((i) => i.group === group);
          return (
            <div key={group}>
              {(!collapsed || isMobile) && (
                <div className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
                  {group}
                </div>
              )}
              <div className="space-y-0.5">
                {groupItems.map((item) => {
                  const active = activeNav === item.key;
                  const Icon = item.icon;
                  const count =
                    item.key === "incidents" && activeIncidentsCount > 0
                      ? activeIncidentsCount
                      : item.key === "approvals" && pendingApprovalsCount > 0
                        ? pendingApprovalsCount
                        : null;
                  return (
                    <button
                      key={item.key}
                      type="button"
                      title={collapsed && !isMobile ? item.label : undefined}
                      onClick={() => {
                        onNavigate(item.key);
                        if (isMobile) setMobileOpen(false);
                      }}
                      className={cn(
                        "flex w-full items-center justify-between gap-2 rounded-md px-2.5 py-1.5 text-left text-[13px] transition",
                        active
                          ? "bg-brand-soft font-medium text-ink-primary ring-1 ring-brand/30"
                          : "text-ink-secondary hover:bg-surface-secondary hover:text-ink-primary",
                        collapsed && !isMobile && "justify-center px-2",
                      )}
                    >
                      <span className="flex min-w-0 items-center gap-2.5">
                        <Icon
                          className={cn(
                            "size-4 shrink-0",
                            active ? "text-brand" : "text-ink-muted",
                          )}
                        />
                        {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
                      </span>
                      {(!collapsed || isMobile) && count !== null && (
                        <span
                          className={cn(
                            "rounded-full px-1.5 py-0.2 font-mono text-[10px] font-semibold tabular-nums",
                            item.key === "approvals"
                              ? "bg-amber-500/20 text-tone-warning"
                              : "bg-surface-secondary text-ink-primary",
                          )}
                        >
                          {count}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      <div className="border-t border-border-subtle px-3.5 py-2.5 text-[11px] text-ink-muted">
        {collapsed && !isMobile ? (
          <div className="text-center font-mono">KP</div>
        ) : (
          <div className="flex items-center justify-between gap-2">
            <span className="truncate">Kolapata Pay Mesh</span>
            <span className="font-mono text-[10px]">v0.1.0</span>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-canvas text-ink-primary">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-border-subtle bg-surface transition-all duration-150 lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col",
          collapsed ? "w-16" : "w-64",
        )}
      >
        {renderSidebarBody(false)}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <button
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setMobileOpen(false)}
            className="fixed inset-0 bg-black/55"
          />
          <aside className="relative z-10 h-full w-72 border-r border-border-subtle bg-surface shadow-2xl">
            {renderSidebarBody(true)}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="relative z-30 shrink-0 border-b border-border-subtle bg-surface/95 backdrop-blur lg:sticky lg:top-0">
          <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-2 px-3 py-2 sm:px-4 sm:py-2.5 lg:px-6">
            {/* Left: Mobile toggle + Breadcrumbs + Environment */}
            <div className="flex min-w-0 items-center gap-2.5 text-xs">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation menu"
                className="rounded-md border border-border-subtle bg-surface-secondary p-1.5 text-ink-secondary hover:text-ink-primary lg:hidden"
              >
                <Menu className="size-4" />
              </button>

              <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5">
                <span className="hidden text-[11px] font-medium uppercase tracking-wider text-ink-muted sm:inline">
                  {activeNavDef.group}
                </span>
                <ChevronRight className="hidden size-3 text-ink-muted sm:inline" />
                <span className="truncate font-semibold text-ink-primary">{activeNavDef.label}</span>
                {breadcrumbEntity && (
                  <>
                    <ChevronRight className="size-3 text-ink-muted" />
                    <span className="truncate font-mono text-[11px] text-brand">
                      {breadcrumbEntity}
                    </span>
                  </>
                )}
              </nav>

              <span className="hidden rounded border border-amber-500/35 bg-amber-500/12 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-tone-warning xl:inline-flex">
                {rd?.environment_label ?? "DEVELOPMENT SIMULATION"}
              </span>
            </div>

            {/* Right: Search, Freshness, Provider, Autonomy, Approvals, Token, Theme, Emergency Stop */}
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <button
                type="button"
                onClick={() => setPaletteOpen(true)}
                className="inline-flex items-center gap-2 rounded-md border border-border-subtle bg-surface-elevated px-2.5 py-1 text-xs text-ink-secondary hover:border-border-strong hover:text-ink-primary"
                aria-label="Open global search (Ctrl+K)"
              >
                <Search className="size-3.5" />
                <span className="hidden sm:inline">Search…</span>
                <kbd className="hidden rounded border border-border-subtle bg-surface px-1 py-0.2 font-mono text-[10px] text-ink-muted md:inline">
                  Ctrl+K
                </kbd>
              </button>

              <div
                className="hidden items-center gap-1.5 rounded-md border border-border-subtle bg-surface-elevated px-2.5 py-1 font-mono text-[11px] text-ink-secondary 2xl:inline-flex"
                title="Latest backend readiness check"
              >
                <span>Freshness:</span>
                <span className="text-ink-primary">
                  {readiness.dataUpdatedAt
                    ? formatRelativeAge((Date.now() - readiness.dataUpdatedAt) / 1000)
                    : "Polling"}
                </span>
              </div>

              <div className="hidden items-center gap-1.5 rounded-md border border-border-subtle bg-surface-elevated px-2 py-1 md:inline-flex">
                <span className="text-ink-muted">Provider</span>
                <span className="font-mono text-[11px] font-medium text-ink-primary">
                  {prov ? `${prov.provider}${prov.model ? `/${prov.model}` : ""}` : "rules"}
                </span>
              </div>

              <div className="flex items-center gap-1.5 rounded-md border border-border-subtle bg-surface-elevated px-2 py-1">
                <span className="text-ink-muted">Autonomy</span>
                <StatusPill status={ctrl?.effective_autonomy ?? "L0"} />
              </div>

              {pendingApprovalsCount > 0 && (
                <button
                  type="button"
                  onClick={() => onNavigate("approvals")}
                  className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/40 bg-amber-500/12 px-2 py-1 font-medium text-tone-warning hover:bg-amber-500/20"
                >
                  <CheckSquare className="size-3.5" />
                  <span>{pendingApprovalsCount} pending</span>
                </button>
              )}

              <div className="hidden items-center gap-1.5 sm:inline-flex">
                <StatusPill status={healthLabel} />
              </div>

              {/* Operator Auth Popover */}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setAuthPopoverOpen((v) => !v)}
                  title={token ? "Operator session unlocked" : "Unlock operator token"}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs transition",
                    token
                      ? "border-emerald-500/35 bg-emerald-500/10 text-tone-success"
                      : "border-border-subtle bg-surface-elevated text-ink-secondary hover:text-ink-primary",
                  )}
                >
                  <KeyRound className="size-3.5" />
                  <span className="hidden xl:inline">{token ? "Operator" : "Locked"}</span>
                </button>
                {authPopoverOpen && (
                  <div className="absolute right-0 top-full z-40 mt-2 w-80 rounded-lg border border-border-subtle bg-surface p-3.5 shadow-xl">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-ink-primary">Operator Session</span>
                      <button
                        type="button"
                        onClick={() => setAuthPopoverOpen(false)}
                        className="text-ink-muted hover:text-ink-primary"
                      >
                        <X className="size-3.5" />
                      </button>
                    </div>
                    <p className="mt-1 text-[11px] text-ink-secondary">
                      Required for launches, approvals, autonomy updates, and Emergency Stop (`tmp/demo/operator-token`). Stored in browser sessionStorage only.
                    </p>
                    <form
                      className="mt-2.5 flex gap-1.5"
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (!tokenDraft.trim()) return;
                        setToken(tokenDraft.trim());
                        setTokenDraft("");
                        setAuthPopoverOpen(false);
                        toast.push({ title: "Operator session unlocked", tone: "success" });
                      }}
                    >
                      <input
                        type="password"
                        value={tokenDraft}
                        onChange={(e) => setTokenDraft(e.target.value)}
                        placeholder={token ? "Replace token…" : "Paste operator token…"}
                        className="min-w-0 flex-1 rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink-primary"
                      />
                      <Button type="submit" variant="primary" size="sm">
                        Unlock
                      </Button>
                    </form>
                    {token && (
                      <div className="mt-2 flex justify-end">
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            clearToken();
                            setAuthPopoverOpen(false);
                            toast.push({ title: "Operator token cleared", tone: "info" });
                          }}
                        >
                          Clear token
                        </Button>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Theme Toggle */}
              <button
                type="button"
                onClick={toggleTheme}
                aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
                title={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
                className="rounded-md border border-border-subtle bg-surface-elevated p-1.5 text-ink-secondary hover:border-border-strong hover:text-ink-primary"
              >
                {theme === "dark" ? <Sun className="size-3.5" /> : <Moon className="size-3.5" />}
              </button>

              {/* Emergency Stop */}
              <Button
                size="sm"
                variant={ctrl?.stopped ? "primary" : "danger"}
                icon={ctrl?.stopped ? <ShieldOff className="size-3.5" /> : <OctagonAlert className="size-3.5" />}
                disabled={!ctrl || !token || killSwitch.isPending}
                loading={killSwitch.isPending}
                title={!token ? "Unlock operator token in header or Settings to toggle Emergency Stop" : undefined}
                onClick={handleEmergencyClick}
              >
                {ctrl?.stopped ? "Release Stop" : "Emergency Stop"}
              </Button>
            </div>
          </div>

          {ctrl?.stopped && (
            <div className="border-t border-red-500/35 bg-red-500/12 px-4 py-1.5 text-center text-xs font-medium text-tone-danger">
              EMERGENCY STOP ACTIVE — All agent runs and automated/autonomous execution are forced to effective L0 until an operator releases the stop.
            </div>
          )}
        </header>

        <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-5 lg:px-6">
          {children}
        </main>

        <footer className="border-t border-border-subtle bg-surface px-4 py-3 text-xs text-ink-secondary lg:px-6">
          <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-3">
              <span className="inline-flex items-center gap-1.5 font-medium text-ink-primary">
                <span
                  aria-hidden="true"
                  className={cn(
                    "size-2 rounded-full",
                    healthLabel === "Healthy"
                      ? "bg-tone-success"
                      : healthLabel === "Degraded"
                        ? "bg-tone-warning"
                        : "bg-tone-danger",
                  )}
                />
                Platform: {healthLabel}
              </span>
              <span>PROHORI.AI v0.1.0</span>
              <span className="hidden sm:inline">·</span>
              <span className="hidden sm:inline">
                Provenance: {rd?.simulator_enabled ? "Isolated Simulation + Live OTel Stack" : "Live Monitor"}
              </span>
            </div>
            <div className="font-mono text-[11px] text-ink-muted">
              Kolapata Pay Mesh · Asia/Dhaka (UTC+6)
            </div>
          </div>
        </footer>
      </div>

      {/* Confirm Emergency Stop Dialog */}
      {confirmEmergency && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label="Confirm Emergency Stop">
          <div className="fixed inset-0 bg-black/60" onClick={() => setConfirmEmergency(false)} />
          <div className="relative z-10 w-full max-w-md rounded-xl border border-red-500/40 bg-surface p-5 shadow-2xl">
            <div className="flex items-center gap-2.5 text-tone-danger">
              <OctagonAlert className="size-5" />
              <h2 className="text-base font-semibold text-ink-primary">Activate Global Emergency Stop?</h2>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-ink-secondary">
              This immediately enforces effective <strong className="text-ink-primary">L0 (Observe only)</strong> across both API replicas and the worker, blocking any further agent execution and remediation proposals. Already applied infrastructure state is preserved and requires explicit inspection.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <Button variant="secondary" size="sm" onClick={() => setConfirmEmergency(false)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                size="sm"
                loading={killSwitch.isPending}
                onClick={() => killSwitch.mutate()}
              >
                Confirm Emergency Stop
              </Button>
            </div>
          </div>
        </div>
      )}

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        navItems={NAV_DEFINITIONS}
        incidents={incidents.data ?? []}
        services={services.data ?? []}
        scenarios={catalog.data ?? []}
        sessions={agentSessions.data ?? []}
        onNavigate={onNavigate}
        onOpenIncident={onOpenIncident}
        onOpenTrace={onOpenTrace}
      />
    </div>
  );
}
