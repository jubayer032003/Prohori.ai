import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import { Search } from "lucide-react";
import { api } from "../api/client";
import { Button } from "../components/ui/Button";
import { Drawer } from "../components/ui/Drawer";
import { IdBadge } from "../components/ui/IdBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState, ErrorState, PageHeader, SkeletonBlock } from "../components/ui/States";
import { StatusPill } from "../components/ui/StatusPill";
import type { NavKey } from "../layouts/nav";
import { formatBstShort, formatHumanLabel } from "../lib/format";
import type { Service } from "../types/api";

export function ServiceTopology({
  onOpenIncident,
  onNavigate,
}: {
  onOpenIncident: (incidentId: string) => void;
  onNavigate: (nav: NavKey) => void;
}) {
  const [search, setSearch] = useState("");
  const [selectedServiceId, setSelectedServiceId] = useState<string | null>(null);

  const topology = useQuery({
    queryKey: ["service-topology"],
    queryFn: api.serviceTopology,
    refetchInterval: 15000,
  });
  const incidents = useQuery({
    queryKey: ["incidents"],
    queryFn: api.incidents,
    refetchInterval: 10000,
  });
  const evaluations = useQuery({
    queryKey: ["slo-evaluations-topology"],
    queryFn: () => api.sloEvaluations(20),
    refetchInterval: 15000,
  });

  const activeByService = useMemo(() => {
    const map = new Map<string, number>();
    for (const inc of incidents.data ?? []) {
      if (!["RESOLVED", "ESCALATED", "CLOSED"].includes(inc.status ?? "")) {
        map.set(inc.service, (map.get(inc.service) ?? 0) + 1);
      }
    }
    return map;
  }, [incidents.data]);

  const evalByService = useMemo(() => {
    const map = new Map<string, string>();
    for (const ev of evaluations.data ?? []) {
      if (!map.has(ev.service) && ev.window?.sli !== null) {
        map.set(ev.service, `${(Number(ev.window.sli) * 100).toFixed(2)}%`);
      }
    }
    return map;
  }, [evaluations.data]);

  // Deterministic BFS layer positioning from catalog topology (not hardcoded to scenarios)
  const { nodes, edges } = useMemo<{ nodes: Node[]; edges: Edge[] }>(() => {
    const svcs = topology.data?.services ?? [];
    const deps = topology.data?.dependencies ?? [];
    if (!svcs.length) return { nodes: [], edges: [] };

    const incoming = new Map<string, number>();
    const adj = new Map<string, string[]>();
    for (const s of svcs) {
      incoming.set(s.id, 0);
      adj.set(s.id, []);
    }
    for (const d of deps) {
      incoming.set(d.downstream_id, (incoming.get(d.downstream_id) ?? 0) + 1);
      adj.get(d.upstream_id)?.push(d.downstream_id);
    }

    const layer = new Map<string, number>();
    const queue = svcs.filter((s) => (incoming.get(s.id) ?? 0) === 0 || s.edge_path).map((s) => s.id);
    for (const id of queue) layer.set(id, 0);
    while (queue.length > 0) {
      const cur = queue.shift()!;
      const curLayer = layer.get(cur) ?? 0;
      for (const nxt of adj.get(cur) ?? []) {
        if ((layer.get(nxt) ?? -1) < curLayer + 1) {
          layer.set(nxt, curLayer + 1);
          queue.push(nxt);
        }
      }
    }

    const buckets = new Map<number, Service[]>();
    for (const s of svcs) {
      const l = layer.get(s.id) ?? 0;
      const arr = buckets.get(l) ?? [];
      arr.push(s);
      buckets.set(l, arr);
    }

    const q = search.trim().toLowerCase();
    const rfNodes: Node[] = [];
    for (const [col, list] of Array.from(buckets.entries()).sort((a, b) => a[0] - b[0])) {
      list.forEach((svc, row) => {
        const openCount = activeByService.get(svc.id) ?? 0;
        const sli = evalByService.get(svc.id);
        const health = openCount > 0 ? "Degraded" : sli ? "Healthy" : "Unknown";
        const matches = !q || svc.id.toLowerCase().includes(q) || svc.name.toLowerCase().includes(q);
        rfNodes.push({
          id: svc.id,
          position: { x: col * 290 + 30, y: row * 125 + 30 },
          data: {
            label: (
              <div className="text-left">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold">{svc.id}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                      health === "Degraded"
                        ? "bg-red-500/20 text-tone-danger"
                        : health === "Healthy"
                          ? "bg-emerald-500/20 text-tone-success"
                          : "bg-surface-secondary text-ink-muted"
                    }`}
                  >
                    {health}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between text-[10px] text-ink-secondary">
                  <span>{svc.owning_team}</span>
                  <span>
                    {openCount > 0 ? `${openCount} active inc` : sli ? `SLI ${sli}` : "No recent eval"}
                  </span>
                </div>
              </div>
            ),
          },
          style: {
            width: 225,
            background: "var(--bg-surface)",
            color: "var(--text-primary)",
            border:
              selectedServiceId === svc.id
                ? "2px solid var(--brand)"
                : openCount > 0
                  ? "1px solid var(--danger)"
                  : "1px solid var(--border-subtle)",
            borderRadius: "8px",
            padding: "8px 10px",
            opacity: matches ? 1 : 0.3,
          },
        });
      });
    }

    const rfEdges: Edge[] = deps.map((d) => ({
      id: `${d.upstream_id}->${d.downstream_id}:${d.route}`,
      source: d.upstream_id,
      target: d.downstream_id,
      label: d.route,
      animated: (activeByService.get(d.downstream_id) ?? 0) > 0,
      markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14 },
      style: {
        stroke: d.user_visible ? "var(--brand)" : "var(--text-muted)",
        strokeDasharray: d.user_visible ? undefined : "4 4",
      },
      labelStyle: { fill: "var(--text-secondary)", fontSize: 10 },
      labelBgStyle: { fill: "var(--bg-surface)" },
    }));

    return { nodes: rfNodes, edges: rfEdges };
  }, [topology.data, activeByService, evalByService, search, selectedServiceId]);

  const selectedService = (topology.data?.services ?? []).find((s) => s.id === selectedServiceId);
  const serviceIncidents = (incidents.data ?? []).filter((i) => i.service === selectedServiceId);
  const serviceDeps = (topology.data?.dependencies ?? []).filter(
    (d) => d.upstream_id === selectedServiceId || d.downstream_id === selectedServiceId,
  );

  return (
    <div className="space-y-5">
      <PageHeader
        title="Kolapata Pay Service Topology"
        subtitle="Interactive directed dependency graph backed by PostgreSQL catalog and live incident overlays. Health stays explicitly Unknown when no evaluation window exists."
        actions={
          <label className="relative flex w-64 items-center">
            <Search className="pointer-events-none absolute left-2.5 size-3.5 text-ink-muted" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Highlight service…"
              className="w-full rounded-md border border-border-subtle bg-surface py-1.5 pl-8 pr-3 text-xs text-ink-primary placeholder:text-ink-muted"
            />
          </label>
        }
      />

      {topology.isError && (
        <ErrorState error={topology.error} onRetry={() => void topology.refetch()} title="Service topology unavailable" />
      )}

      <Panel
        dense
        title="Interactive Dependency Map"
        subtitle="Click any node to inspect dependencies, active incidents, and reliability status."
        aside={
          <div className="flex items-center gap-3 text-[11px] text-ink-secondary">
            <span className="inline-flex items-center gap-1"><span className="h-0.5 w-4 bg-brand" /> User-visible route</span>
            <span className="inline-flex items-center gap-1"><span className="h-0.5 w-4 border-t border-dashed border-ink-muted" /> Internal edge</span>
          </div>
        }
      >
        {topology.isPending ? (
          <SkeletonBlock rows={6} />
        ) : nodes.length === 0 ? (
          <EmptyState title="No services registered" description="Seed the Kolapata Pay catalog to populate topology." />
        ) : (
          <div className="h-[480px] w-full overflow-hidden rounded-md border border-border-subtle bg-canvas">
            <ReactFlow
              nodes={nodes}
              edges={edges}
              onNodeClick={(_, node) => setSelectedServiceId(node.id)}
              fitView
              fitViewOptions={{ padding: 0.2 }}
              minZoom={0.4}
              maxZoom={1.6}
            >
              <Background gap={20} size={1} color="var(--border-subtle)" />
              <Controls position="top-right" />
              <MiniMap
                position="bottom-left"
                nodeColor="var(--bg-surface-2)"
                maskColor="rgba(11, 16, 24, 0.65)"
                style={{
                  backgroundColor: "var(--bg-surface)",
                  border: "1px solid var(--border-subtle)",
                  width: 120,
                  height: 76,
                }}
              />
            </ReactFlow>
          </div>
        )}
      </Panel>

      {/* Accessible Text Inventory Table Fallback */}
      {topology.data && (
        <Panel dense title="Service & Dependency Inventory">
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            {topology.data.services.map((svc) => {
              const openCount = activeByService.get(svc.id) ?? 0;
              return (
                <button
                  key={svc.id}
                  type="button"
                  onClick={() => setSelectedServiceId(svc.id)}
                  className="rounded border border-border-subtle bg-surface-elevated p-3 text-left hover:border-brand/50"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-ink-primary">{svc.id}</span>
                    <StatusPill status={openCount > 0 ? "degraded" : "healthy"} />
                  </div>
                  <div className="mt-1 text-[11px] text-ink-secondary">{svc.name} · {svc.owning_team}</div>
                </button>
              );
            })}
          </div>
        </Panel>
      )}

      <Drawer
        open={Boolean(selectedService)}
        onClose={() => setSelectedServiceId(null)}
        title={selectedService ? `${selectedService.name} (${selectedService.id})` : "Service"}
        subtitle={selectedService ? `${selectedService.owning_team} · ${selectedService.critical_path ? "Critical Path" : "Standard"}` : undefined}
      >
        {selectedService && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => onNavigate("reliability")}>
                Open Reliability
              </Button>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("evidence")}>
                Explore Signals
              </Button>
            </div>

            <div>
              <h3 className="mb-2 font-semibold text-ink-primary">Dependencies ({serviceDeps.length})</h3>
              <ul className="space-y-1.5">
                {serviceDeps.map((d) => (
                  <li key={`${d.upstream_id}-${d.downstream_id}-${d.route}`} className="flex items-center justify-between rounded border border-border-subtle bg-surface-elevated px-2.5 py-1.5 font-mono">
                    <span>
                      {d.upstream_id} → {d.downstream_id}
                    </span>
                    <span className="text-ink-muted">{d.route}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="mb-2 font-semibold text-ink-primary">Incidents ({serviceIncidents.length})</h3>
              {serviceIncidents.length === 0 ? (
                <p className="text-ink-muted">No incidents recorded for this service.</p>
              ) : (
                <ul className="space-y-2">
                  {serviceIncidents.slice(0, 8).map((inc) => (
                    <li key={inc.id} className="rounded border border-border-subtle bg-surface-elevated p-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <StatusPill status={inc.severity} />
                        <StatusPill status={inc.status ?? "DETECTED"} />
                      </div>
                      <div className="mt-1 font-medium text-ink-primary">{formatHumanLabel(inc.condition)}</div>
                      <div className="mt-1 flex items-center justify-between">
                        <IdBadge id={inc.id} keep={8} onClick={() => onOpenIncident(inc.id)} />
                        <span className="text-[11px] text-ink-muted">{formatBstShort(inc.detected_at)}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
