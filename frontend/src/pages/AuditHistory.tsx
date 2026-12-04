import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { Drawer } from "../components/ui/Drawer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, PageHeader, SkeletonBlock } from "../components/ui/States";
import { formatBst, formatBstShort, formatHumanLabel } from "../lib/format";
import type { AuditEvent } from "../types/models";

export function AuditHistory({ onOpenIncident }: { onOpenIncident: (incidentId: string) => void }) {
  const [aggregateFilter, setAggregateFilter] = useState("");
  const [eventTypeFilter, setEventTypeFilter] = useState("");
  const [selectedEvent, setSelectedEvent] = useState<AuditEvent | null>(null);

  const events = useQuery({
    queryKey: ["audit-events", aggregateFilter, eventTypeFilter],
    queryFn: () =>
      api.auditEvents({
        limit: 80,
        aggregate_id: aggregateFilter.trim() || undefined,
        event_type: eventTypeFilter.trim() || undefined,
      }),
    refetchInterval: 10000,
  });

  const rows = events.data?.items ?? [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Audit History"
        subtitle="Append-only PostgreSQL domain event log ordered newest-first. Historical events remain distinct from current aggregate projections."
      />

      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border-subtle bg-surface p-3.5 text-xs">
        <label className="relative flex flex-1 min-w-[220px] items-center">
          <Search className="pointer-events-none absolute left-2.5 size-3.5 text-ink-muted" />
          <input
            type="search"
            value={aggregateFilter}
            onChange={(e) => setAggregateFilter(e.target.value)}
            placeholder="Exact aggregate ID (incident-…, saga-…, safe-…)…"
            className="w-full rounded-md border border-border-subtle bg-canvas py-1.5 pl-8 pr-3 font-mono text-xs text-ink-primary placeholder:text-ink-muted"
          />
        </label>
        <input
          type="search"
          value={eventTypeFilter}
          onChange={(e) => setEventTypeFilter(e.target.value)}
          placeholder="Exact event_type (e.g. incident_detected)…"
          className="w-64 rounded-md border border-border-subtle bg-canvas px-3 py-1.5 font-mono text-xs text-ink-primary placeholder:text-ink-muted"
        />
        {(aggregateFilter || eventTypeFilter) && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setAggregateFilter("");
              setEventTypeFilter("");
            }}
          >
            Reset
          </Button>
        )}
      </div>

      {events.isError && <ErrorState error={events.error} onRetry={() => void events.refetch()} title="Audit store error" />}

      <Panel dense title={`Recorded Events (${rows.length})`}>
        {events.isPending ? (
          <SkeletonBlock rows={6} />
        ) : rows.length === 0 ? (
          <EmptyState
            title="No matching audit events"
            description="Clear filters or run a scenario in Scenario Lab to record append-only domain events."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border-subtle text-[11px] uppercase text-ink-muted">
                  <th className="py-2 pr-3">Seq</th>
                  <th className="py-2 pr-3">Event Type</th>
                  <th className="py-2 pr-3">Aggregate</th>
                  <th className="py-2 pr-3">Ver</th>
                  <th className="py-2 pr-3">Correlation</th>
                  <th className="py-2 pr-3">Occurred (BST)</th>
                  <th className="py-2 text-right">Payload</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {rows.map((evt) => (
                  <tr key={evt.event_id} className="hover:bg-surface-elevated">
                    <td className="py-2 pr-3 font-mono text-ink-muted">#{evt.sequence}</td>
                    <td className="py-2 pr-3 font-mono font-medium text-ink-primary">
                      {formatHumanLabel(evt.event_type)}
                    </td>
                    <td className="py-2 pr-3">
                      <IdBadge
                        id={evt.aggregate_id}
                        keep={10}
                        onClick={
                          evt.aggregate_id.startsWith("incident-")
                            ? () => onOpenIncident(evt.aggregate_id)
                            : undefined
                        }
                      />
                    </td>
                    <td className="py-2 pr-3 font-mono text-ink-secondary">v{evt.aggregate_version}</td>
                    <td className="py-2 pr-3 font-mono text-[11px] text-ink-muted">
                      {evt.correlation_id.slice(0, 12)}…
                    </td>
                    <td className="py-2 pr-3 font-mono text-[11px] text-ink-secondary">
                      {formatBstShort(evt.occurred_at)}
                    </td>
                    <td className="py-2 text-right">
                      <Button size="sm" variant="ghost" onClick={() => setSelectedEvent(evt)}>
                        Inspect
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <Drawer
        open={Boolean(selectedEvent)}
        onClose={() => setSelectedEvent(null)}
        title={selectedEvent ? `Event #${selectedEvent.sequence}: ${selectedEvent.event_type}` : "Event"}
        subtitle={selectedEvent ? formatBst(selectedEvent.occurred_at) : undefined}
      >
        {selectedEvent && (
          <div className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
              <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                <span className="text-ink-muted">Event ID:</span> {selectedEvent.event_id}
              </div>
              <div className="rounded border border-border-subtle bg-surface-elevated p-2">
                <span className="text-ink-muted">Correlation:</span> {selectedEvent.correlation_id}
              </div>
            </div>
            <pre className="overflow-x-auto rounded-lg border border-border-subtle bg-canvas p-3 font-mono text-[11px] text-ink-primary">
              {JSON.stringify(selectedEvent.payload, null, 2)}
            </pre>
          </div>
        )}
      </Drawer>
    </div>
  );
}
