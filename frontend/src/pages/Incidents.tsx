import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowDownUp, Search } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, MetricCard, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import { formatBstShort, formatHumanLabel } from "../lib/format";

const FILTER_STORAGE = "prohori.ui.incidentFilters";

interface FilterPrefs {
  search: string;
  severity: string;
  status: string;
  service: string;
  sortBy: "detected_at" | "severity" | "service";
  sortDir: "desc" | "asc";
}

function loadFilters(): FilterPrefs {
  try {
    const raw = window.localStorage.getItem(FILTER_STORAGE);
    if (raw) return JSON.parse(raw) as FilterPrefs;
  } catch {
    // Ignore invalid stored filters.
  }
  return {
    search: "",
    severity: "ALL",
    status: "ALL",
    service: "ALL",
    sortBy: "detected_at",
    sortDir: "desc",
  };
}

export function Incidents({ onOpenIncident }: { onOpenIncident: (incidentId: string) => void }) {
  const [filters, setFilters] = useState<FilterPrefs>(loadFilters);
  const [page, setPage] = useState(0);
  const pageSize = 15;

  useEffect(() => {
    try {
      window.localStorage.setItem(FILTER_STORAGE, JSON.stringify(filters));
    } catch {
      // Ignore storage failures.
    }
  }, [filters]);

  const incidents = useQuery({
    queryKey: ["incidents"],
    queryFn: api.incidents,
    refetchInterval: 8000,
  });
  const services = useQuery({ queryKey: ["services"], queryFn: api.services });
  const alertGroups = useQuery({
    queryKey: ["platform-alert-groups"],
    queryFn: api.platformAlertGroups,
    refetchInterval: 15000,
  });

  const rows = useMemo(() => {
    const q = filters.search.trim().toLowerCase();
    const list = (incidents.data ?? []).filter((inc) => {
      if (filters.severity !== "ALL" && inc.severity !== filters.severity) return false;
      if (filters.status !== "ALL" && (inc.status ?? "") !== filters.status) return false;
      if (filters.service !== "ALL" && inc.service !== filters.service) return false;
      if (
        q &&
        !(
          inc.id.toLowerCase().includes(q) ||
          inc.service.toLowerCase().includes(q) ||
          inc.condition.toLowerCase().includes(q) ||
          (inc.attribution ?? "").toLowerCase().includes(q)
        )
      ) {
        return false;
      }
      return true;
    });

    const sevRank: Record<string, number> = { "SEV-1": 1, "SEV-2": 2, "SEV-3": 3 };
    return [...list].sort((a, b) => {
      let cmp = 0;
      if (filters.sortBy === "detected_at") {
        cmp = Date.parse(a.detected_at) - Date.parse(b.detected_at);
      } else if (filters.sortBy === "severity") {
        cmp = (sevRank[a.severity] ?? 9) - (sevRank[b.severity] ?? 9);
      } else {
        cmp = a.service.localeCompare(b.service);
      }
      return filters.sortDir === "desc" ? -cmp : cmp;
    });
  }, [incidents.data, filters]);

  const paged = rows.slice(page * pageSize, (page + 1) * pageSize);
  const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));

  const all = incidents.data ?? [];
  const sev1 = all.filter((i) => i.severity === "SEV-1").length;
  const sev2 = all.filter((i) => i.severity === "SEV-2").length;
  const openCount = all.filter((i) => !["RESOLVED", "ESCALATED", "CLOSED"].includes(i.status ?? "")).length;
  const resolvedCount = all.filter((i) => i.status === "RESOLVED").length;

  const toggleSort = (col: FilterPrefs["sortBy"]) => {
    setFilters((f) => ({
      ...f,
      sortBy: col,
      sortDir: f.sortBy === col && f.sortDir === "desc" ? "asc" : "desc",
    }));
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Incident Inbox"
        subtitle="Filterable incident queue with persistent preferences, severity separation, alert grouping context, and direct access to each Unified Incident Workspace."
      />

      {incidents.isError && (
        <ErrorState error={incidents.error} onRetry={() => void incidents.refetch()} title="Failed to load incidents" />
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Open / Active" value={openCount} tone={openCount > 0 ? "warning" : "success"} />
        <MetricCard label="SEV-1 Critical" value={sev1} tone={sev1 > 0 ? "danger" : "success"} />
        <MetricCard label="SEV-2 Elevated" value={sev2} tone={sev2 > 0 ? "warning" : "neutral"} />
        <MetricCard label="Resolved" value={resolvedCount} tone="success" />
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2.5 rounded-lg border border-border-subtle bg-surface p-3.5 text-xs">
        <label className="relative flex min-w-[220px] flex-1 items-center">
          <Search className="pointer-events-none absolute left-2.5 size-3.5 text-ink-muted" />
          <input
            type="search"
            value={filters.search}
            onChange={(e) => {
              setPage(0);
              setFilters((f) => ({ ...f, search: e.target.value }));
            }}
            placeholder="Search incident ID, service, condition…"
            className="w-full rounded-md border border-border-subtle bg-canvas py-1.5 pl-8 pr-3 text-xs text-ink-primary placeholder:text-ink-muted"
          />
        </label>

        <select
          aria-label="Filter severity"
          value={filters.severity}
          onChange={(e) => {
            setPage(0);
            setFilters((f) => ({ ...f, severity: e.target.value }));
          }}
          className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
        >
          <option value="ALL">All severities</option>
          <option value="SEV-1">SEV-1</option>
          <option value="SEV-2">SEV-2</option>
          <option value="SEV-3">SEV-3</option>
        </select>

        <select
          aria-label="Filter status"
          value={filters.status}
          onChange={(e) => {
            setPage(0);
            setFilters((f) => ({ ...f, status: e.target.value }));
          }}
          className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
        >
          <option value="ALL">All statuses</option>
          <option value="DETECTED">DETECTED</option>
          <option value="ATTRIBUTING">ATTRIBUTING</option>
          <option value="ATTRIBUTED">ATTRIBUTED</option>
          <option value="NEEDS_REVIEW">NEEDS REVIEW</option>
          <option value="RESOLVED">RESOLVED</option>
          <option value="ESCALATED">ESCALATED</option>
        </select>

        <select
          aria-label="Filter service"
          value={filters.service}
          onChange={(e) => {
            setPage(0);
            setFilters((f) => ({ ...f, service: e.target.value }));
          }}
          className="rounded-md border border-border-subtle bg-canvas px-2.5 py-1.5 text-xs text-ink-primary"
        >
          <option value="ALL">All services</option>
          {(services.data ?? []).map((svc) => (
            <option key={svc.id} value={svc.id}>
              {svc.id}
            </option>
          ))}
        </select>

        {(filters.search || filters.severity !== "ALL" || filters.status !== "ALL" || filters.service !== "ALL") && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setPage(0);
              setFilters({
                search: "",
                severity: "ALL",
                status: "ALL",
                service: "ALL",
                sortBy: "detected_at",
                sortDir: "desc",
              });
            }}
          >
            Reset
          </Button>
        )}
      </div>

      {/* Incident Table */}
      <Panel
        dense
        title={`Incidents (${rows.length})`}
        aside={
          <div className="flex items-center gap-2 text-xs text-ink-secondary">
            <span>
              Page {page + 1} / {totalPages}
            </span>
            <Button size="sm" variant="secondary" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
              Prev
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={page + 1 >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        }
      >
        {incidents.isPending ? (
          <SkeletonBlock rows={6} />
        ) : paged.length === 0 ? (
          <EmptyState
            title="No matching incidents"
            description="Adjust your search/filter selection or run a scenario in Scenario Lab."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border-subtle text-[11px] uppercase text-ink-muted">
                  <th className="py-2 pr-3">
                    <button type="button" onClick={() => toggleSort("severity")} className="inline-flex items-center gap-1 hover:text-ink-primary">
                      Severity <ArrowDownUp className="size-3" />
                    </button>
                  </th>
                  <th className="py-2 pr-3">Incident ID</th>
                  <th className="py-2 pr-3">
                    <button type="button" onClick={() => toggleSort("service")} className="inline-flex items-center gap-1 hover:text-ink-primary">
                      Service <ArrowDownUp className="size-3" />
                    </button>
                  </th>
                  <th className="py-2 pr-3">Condition &amp; Evidence</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Attribution</th>
                  <th className="py-2 pr-3">
                    <button type="button" onClick={() => toggleSort("detected_at")} className="inline-flex items-center gap-1 hover:text-ink-primary">
                      Detected (BST) <ArrowDownUp className="size-3" />
                    </button>
                  </th>
                  <th className="py-2 text-right">Workspace</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {paged.map((inc) => (
                  <tr key={inc.id} className="hover:bg-surface-elevated">
                    <td className="py-2.5 pr-3">
                      <StatusPill status={inc.severity} />
                    </td>
                    <td className="py-2.5 pr-3">
                      <IdBadge id={inc.id} keep={10} onClick={() => onOpenIncident(inc.id)} />
                    </td>
                    <td className="py-2.5 pr-3 font-mono font-medium text-ink-primary">
                      {inc.service}
                    </td>
                    <td className="py-2.5 pr-3">
                      <div className="font-medium text-ink-primary">{formatHumanLabel(inc.condition)}</div>
                      <div className="text-[11px] text-ink-muted">
                        {inc.route ? `route ${inc.route}` : "service-wide"} ·{" "}
                        {inc.evidence_count ?? inc.evidence_ids?.length ?? 0} evidence
                      </div>
                    </td>
                    <td className="py-2.5 pr-3">
                      <StatusPill status={inc.status ?? "DETECTED"} />
                    </td>
                    <td className="py-2.5 pr-3">
                      <StatusPill status={inc.attribution} />
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-ink-secondary">
                      {formatBstShort(inc.detected_at)}
                    </td>
                    <td className="py-2.5 text-right">
                      <Button size="sm" variant="primary" onClick={() => onOpenIncident(inc.id)}>
                        Open Workspace
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {/* Alert Grouping Summary */}
      <Panel
        dense
        title="Confirmed Shared-Cause Incident Groups"
        subtitle="Preserves individual incident records and separates unrelated incidents (Scenario O)."
      >
        {alertGroups.isError ? (
          <ErrorState error={alertGroups.error} onRetry={() => void alertGroups.refetch()} />
        ) : (alertGroups.data?.groups ?? []).length === 0 ? (
          <p className="text-xs text-ink-secondary">
            No confirmed shared-cause clusters in the recent window.{" "}
            {(alertGroups.data?.ungrouped.length ?? 0) > 0 &&
              `${alertGroups.data!.ungrouped.length} unrelated/independent incident(s) remain ungrouped.`}
          </p>
        ) : (
          <div className="space-y-2.5 text-xs">
            {alertGroups.data!.groups.map((grp) => (
              <div key={grp.primary} className="rounded-md border border-border-subtle bg-surface-elevated p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-ink-primary">
                    Shared cause: {grp.dependency}
                  </span>
                  <StatusPill status={grp.status} />
                </div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {grp.members.map((m) => (
                    <button
                      key={m.incident}
                      type="button"
                      onClick={() => onOpenIncident(m.incident)}
                      className="inline-flex items-center gap-1.5 rounded border border-border-subtle bg-surface px-2 py-1 hover:border-brand/50"
                    >
                      <span className="font-mono font-medium text-ink-primary">{m.service}</span>
                      <span className="text-ink-muted">
                        ({m.incident === grp.primary ? "Primary" : "Related"} · {m.evidence.length} ev)
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
