import { useState } from "react";
import { Columns2, FileDiff } from "lucide-react";
import type { FieldChange } from "../../types/investigation";
import { cn } from "../../lib/utils";
import { ProvenanceBadge } from "./States";

export type DiffOrigin =
  | "Historical Change"
  | "Proposed Remediation"
  | "Authorized Remediation"
  | "Applied Configuration";

export function ConfigDiffViewer({
  resourceKind,
  resourceName,
  namespace,
  source,
  revision,
  origin,
  fields,
  provenance,
}: {
  resourceKind?: string;
  resourceName?: string;
  namespace?: string;
  source?: string;
  revision?: string | null;
  origin: DiffOrigin;
  fields: Array<
    Pick<FieldChange, "path" | "before" | "after"> & { operation?: string }
  >;
  provenance?: string;
}) {
  const [layout, setLayout] = useState<"unified" | "split">("unified");

  if (!fields.length) {
    return (
      <div className="rounded-md border border-border-subtle bg-surface-elevated px-3 py-2 text-xs text-ink-secondary">
        No observed field-level differences recorded ({origin}). Complete target manifests are not invented from partial observations.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border-subtle bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle bg-surface-elevated px-3.5 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded border border-brand/30 bg-brand-soft px-2 py-0.5 font-medium text-brand">
            <FileDiff className="size-3" />
            {origin}
          </span>
          {(resourceKind || resourceName) && (
            <span className="font-mono font-medium text-ink-primary">
              {resourceKind ? `${resourceKind}/` : ""}
              {namespace ? `${namespace}/` : ""}
              {resourceName}
            </span>
          )}
          {source && (
            <span className="rounded border border-border-subtle bg-surface-secondary px-1.5 py-0.5 font-mono text-[10px] text-ink-secondary">
              {source}
            </span>
          )}
          {revision && (
            <span className="font-mono text-[11px] text-ink-muted" title={revision}>
              rev {revision.slice(0, 10)}
            </span>
          )}
          {provenance && <ProvenanceBadge provenance={provenance} />}
        </div>

        <div className="inline-flex rounded-md border border-border-subtle bg-surface-secondary p-0.5 text-[11px]">
          <button
            type="button"
            onClick={() => setLayout("unified")}
            className={cn(
              "rounded px-2 py-0.5",
              layout === "unified"
                ? "bg-surface text-ink-primary shadow-sm"
                : "text-ink-secondary hover:text-ink-primary",
            )}
          >
            Unified
          </button>
          <button
            type="button"
            onClick={() => setLayout("split")}
            className={cn(
              "inline-flex items-center gap-1 rounded px-2 py-0.5",
              layout === "split"
                ? "bg-surface text-ink-primary shadow-sm"
                : "text-ink-secondary hover:text-ink-primary",
            )}
          >
            <Columns2 className="size-3" />
            Side-by-side
          </button>
        </div>
      </div>

      {layout === "unified" ? (
        <div className="divide-y divide-border-subtle font-mono text-xs">
          {fields.map((field, index) => {
            const pathText = field.path.join(".");
            return (
              <div key={`${pathText}-${index}`} className="bg-surface">
                <div className="flex items-center justify-between bg-surface-elevated/60 px-3.5 py-1.5 text-[11px] text-ink-secondary">
                  <span>{pathText}</span>
                  {field.operation && (
                    <span className="uppercase tracking-wide text-ink-muted">{field.operation}</span>
                  )}
                </div>
                <div className="overflow-x-auto">
                  <div className="flex items-baseline gap-2 bg-red-500/10 px-3.5 py-1 text-tone-danger">
                    <span className="w-4 shrink-0 select-none font-bold">-</span>
                    <span>{JSON.stringify(field.before)}</span>
                  </div>
                  <div className="flex items-baseline gap-2 bg-emerald-500/10 px-3.5 py-1 text-tone-success">
                    <span className="w-4 shrink-0 select-none font-bold">+</span>
                    <span>{JSON.stringify(field.after)}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-border-subtle bg-surface-elevated text-[11px] uppercase text-ink-muted">
                <th className="px-3.5 py-1.5">Field path</th>
                <th className="px-3.5 py-1.5">Before</th>
                <th className="px-3.5 py-1.5">After</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-subtle">
              {fields.map((field, index) => (
                <tr key={`${field.path.join(".")}-${index}`}>
                  <td className="px-3.5 py-2 text-ink-primary">{field.path.join(".")}</td>
                  <td className="bg-red-500/10 px-3.5 py-2 text-tone-danger">
                    {JSON.stringify(field.before)}
                  </td>
                  <td className="bg-emerald-500/10 px-3.5 py-2 text-tone-success">
                    {JSON.stringify(field.after)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
