import { cn } from "../../lib/utils";

export function StatusPill({ status }: { status: string }) {
  const healthy = status === "implemented" || status === "ready";
  const unavailable = status === "unavailable";
  return (
    <span
      className={cn(
        "inline-flex rounded-full border px-2.5 py-1 font-mono text-[11px] uppercase tracking-wide",
        healthy && "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
        unavailable && "border-red-500/30 bg-red-500/10 text-red-300",
        !healthy && !unavailable && "border-amber-500/30 bg-amber-500/10 text-amber-300",
      )}
    >
      {status}
    </span>
  );
}
