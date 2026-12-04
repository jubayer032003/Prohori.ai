import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { Panel } from "../components/ui/Panel";
import { StatusPill } from "../components/ui/StatusPill";

const bst = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", { timeZone: "Asia/Dhaka" }) + " BST";

export function Incidents({ onOpenIncident }: { onOpenIncident: (incidentId: string) => void }) {
  const [severityFilter, setSeverityFilter] = useState("ALL");
  const incidents = useQuery({
    queryKey: ["incidents"],
    queryFn: api.incidents,
    refetchInterval: 5000,
  });

  const rows = (incidents.data ?? []).filter(
    (item) => severityFilter === "ALL" || item.severity === severityFilter,
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-white">Incidents</h1>
          <p className="text-sm text-slate-400">
            Persisted incident projections with append-only lifecycle history.
          </p>
        </div>
        <select
          aria-label="Filter severity"
          className="rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200"
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
        >
          <option value="ALL">All severities</option>
          <option value="SEV-1">SEV-1</option>
          <option value="SEV-2">SEV-2</option>
          <option value="SEV-3">SEV-3</option>
        </select>
      </div>

      <Panel title={`Incident List (${rows.length})`}>
        {incidents.isPending && <p className="text-sm text-slate-400">Loading incidents…</p>}
        {incidents.isError && (
          <p role="alert" className="text-sm text-red-300">
            Failed to load incidents: {incidents.error.message}
          </p>
        )}
        {!incidents.isPending && rows.length === 0 && (
          <p className="text-sm text-slate-500">No recorded incidents matching filter.</p>
        )}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Severity</th>
                  <th className="py-2 pr-3">Service</th>
                  <th className="py-2 pr-3">Condition</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Attribution</th>
                  <th className="py-2 pr-3">Detected (BST)</th>
                  <th className="py-2">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {rows.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2.5 pr-3">
                      <StatusPill status={item.severity} />
                    </td>
                    <td className="py-2.5 pr-3 font-medium text-white">{item.service}</td>
                    <td className="py-2.5 pr-3 text-slate-300">
                      {item.condition.replaceAll("_", " ")}
                    </td>
                    <td className="py-2.5 pr-3">
                      <StatusPill status={item.status ?? "DETECTED"} />
                    </td>
                    <td className="py-2.5 pr-3 text-slate-300">{item.attribution}</td>
                    <td className="py-2.5 pr-3 text-slate-400">{bst(item.detected_at)}</td>
                    <td className="py-2.5">
                      <button
                        type="button"
                        onClick={() => onOpenIncident(item.id)}
                        className="text-sky-300 underline hover:text-sky-200"
                      >
                        Investigate
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
