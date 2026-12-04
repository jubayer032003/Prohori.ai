import { useEffect, useMemo, useState } from "react";
import { ArrowRight, CornerDownLeft, Search, X } from "lucide-react";
import type { NavKey } from "../../layouts/nav";
import type { Service } from "../../types/api";
import type { AgentSession } from "../../types/agent";
import type { Incident } from "../../types/models";
import type { ScenarioCatalogItem } from "../../types/scenario";

export interface PaletteItem {
  id: string;
  group: "Navigation" | "Incident" | "Scenario" | "Service" | "Agent Session" | "Trace Lookup";
  title: string;
  subtitle?: string;
  action: () => void;
}

export function CommandPalette({
  open,
  onClose,
  navItems,
  incidents,
  services,
  scenarios,
  sessions,
  onNavigate,
  onOpenIncident,
  onOpenTrace,
}: {
  open: boolean;
  onClose: () => void;
  navItems: Array<{ key: NavKey; label: string; group: string }>;
  incidents: Incident[];
  services: Service[];
  scenarios: ScenarioCatalogItem[];
  sessions: AgentSession[];
  onNavigate: (nav: NavKey) => void;
  onOpenIncident: (incidentId: string) => void;
  onOpenTrace: (traceId: string) => void;
}) {
  const [query, setQuery] = useState("");
  const [selectedIdx, setSelectedIdx] = useState(0);

  useEffect(() => {
    if (open) {
      setQuery("");
      setSelectedIdx(0);
    }
  }, [open]);

  const items = useMemo<PaletteItem[]>(() => {
    const q = query.trim().toLowerCase();
    const list: PaletteItem[] = [];

    if (/^[0-9a-f]{32}$/i.test(query.trim())) {
      const traceId = query.trim().toLowerCase();
      list.push({
        id: `trace-${traceId}`,
        group: "Trace Lookup",
        title: `Inspect distributed trace ${traceId}`,
        subtitle: "Open Operational Trace Waterfall",
        action: () => onOpenTrace(traceId),
      });
    }

    for (const nav of navItems) {
      if (!q || nav.label.toLowerCase().includes(q) || nav.group.toLowerCase().includes(q)) {
        list.push({
          id: `nav-${nav.key}`,
          group: "Navigation",
          title: nav.label,
          subtitle: nav.group,
          action: () => onNavigate(nav.key),
        });
      }
    }

    for (const sc of scenarios) {
      if (
        !q ||
        sc.id.toLowerCase() === q ||
        sc.title.toLowerCase().includes(q) ||
        sc.category.toLowerCase().includes(q)
      ) {
        list.push({
          id: `sc-${sc.id}`,
          group: "Scenario",
          title: `Scenario ${sc.id}: ${sc.title}`,
          subtitle: `${sc.category} · ${sc.readiness}`,
          action: () => onNavigate("scenario-lab"),
        });
      }
    }

    for (const inc of incidents.slice(0, 25)) {
      if (
        !q ||
        inc.id.toLowerCase().includes(q) ||
        inc.service.toLowerCase().includes(q) ||
        inc.condition.toLowerCase().includes(q) ||
        (inc.status ?? "").toLowerCase().includes(q)
      ) {
        list.push({
          id: `inc-${inc.id}`,
          group: "Incident",
          title: `${inc.severity} · ${inc.service} (${inc.status ?? "OPEN"})`,
          subtitle: `${inc.condition} · ${inc.id}`,
          action: () => onOpenIncident(inc.id),
        });
      }
    }

    for (const svc of services) {
      if (!q || svc.id.toLowerCase().includes(q) || svc.name.toLowerCase().includes(q)) {
        list.push({
          id: `svc-${svc.id}`,
          group: "Service",
          title: `${svc.name} (${svc.id})`,
          subtitle: `${svc.owning_team}${svc.critical_path ? " · Critical Path" : ""}`,
          action: () => onNavigate("topology"),
        });
      }
    }

    for (const sess of sessions.slice(0, 10)) {
      if (!q || sess.id.toLowerCase().includes(q) || sess.incident_id.toLowerCase().includes(q)) {
        list.push({
          id: `agent-${sess.id}`,
          group: "Agent Session",
          title: `Session ${sess.id.slice(0, 14)}… (${sess.state})`,
          subtitle: `Incident ${sess.incident_id} · ${sess.provider ?? "rules"}`,
          action: () => onNavigate("agent"),
        });
      }
    }

    return list.slice(0, 24);
  }, [query, navItems, scenarios, incidents, services, sessions, onNavigate, onOpenIncident, onOpenTrace]);

  useEffect(() => {
    setSelectedIdx(0);
  }, [query]);

  if (!open) return null;

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      setSelectedIdx((i) => Math.min(items.length - 1, i + 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setSelectedIdx((i) => Math.max(0, i - 1));
    } else if (event.key === "Enter" && items[selectedIdx]) {
      event.preventDefault();
      items[selectedIdx].action();
      onClose();
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center px-4 pt-[12vh]"
      role="dialog"
      aria-modal="true"
      aria-label="Global command palette"
      onKeyDown={onKeyDown}
    >
      <button
        type="button"
        aria-label="Close search"
        onClick={onClose}
        className="fixed inset-0 bg-black/60 backdrop-blur-[1px]"
      />
      <div className="relative z-10 w-full max-w-xl overflow-hidden rounded-xl border border-border-subtle bg-surface shadow-2xl">
        <div className="flex items-center gap-2 border-b border-border-subtle px-4 py-3">
          <Search className="size-4 shrink-0 text-ink-muted" />
          <input
            type="text"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search pages, incidents, services, scenarios A–R, or paste 32-hex trace ID..."
            className="w-full bg-transparent text-sm text-ink-primary placeholder:text-ink-muted focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close palette"
            className="rounded p-1 text-ink-muted hover:text-ink-primary"
          >
            <X className="size-4" />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto p-2">
          {items.length === 0 ? (
            <p className="px-3 py-6 text-center text-xs text-ink-secondary">
              No matching pages, incidents, scenarios, or services.
            </p>
          ) : (
            <ul className="space-y-0.5">
              {items.map((item, idx) => {
                const active = idx === selectedIdx;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onMouseEnter={() => setSelectedIdx(idx)}
                      onClick={() => {
                        item.action();
                        onClose();
                      }}
                      className={`flex w-full items-center justify-between gap-3 rounded-md px-3 py-2 text-left text-xs ${
                        active
                          ? "bg-brand-soft text-ink-primary"
                          : "text-ink-secondary hover:bg-surface-secondary"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="truncate font-medium text-ink-primary">{item.title}</div>
                        {item.subtitle && (
                          <div className="truncate text-[11px] text-ink-muted">{item.subtitle}</div>
                        )}
                      </div>
                      <span className="flex shrink-0 items-center gap-1.5 text-[10px] uppercase tracking-wider text-ink-muted">
                        <span>{item.group}</span>
                        {active ? <CornerDownLeft className="size-3 text-brand" /> : <ArrowRight className="size-3" />}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-border-subtle bg-surface-elevated px-4 py-2 text-[11px] text-ink-muted">
          <span>↑↓ navigate · Enter open · Esc close</span>
          <span>Bounded live entity index</span>
        </div>
      </div>
    </div>
  );
}
