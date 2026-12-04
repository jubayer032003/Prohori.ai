import { cn } from "../../lib/utils";

const GREEN = new Set([
  "implemented",
  "ready",
  "READY",
  "COMPLETED",
  "Completed",
  "PASS",
  "RESOLVED",
  "healthy",
  "operational",
  "available",
  "authorized",
  "verified",
  "verified_recovery",
]);

const RED = new Set([
  "unavailable",
  "UNAVAILABLE",
  "FAILED",
  "Failed",
  "FAIL",
  "blocked",
  "Blocked",
  "ESCALATED",
  "rejected",
  "budget_exhausted",
]);

const SKY = new Set(["RUNNING", "Running", "replaying", "investigating", "agent_running", "verifying"]);
const MUTED = new Set(["Pending", "Not Applicable", "disabled"]);

export function StatusPill({ status }: { status: string }) {
  const isGreen = GREEN.has(status);
  const isRed = RED.has(status);
  const isSky = SKY.has(status);
  const isMuted = MUTED.has(status);
  return (
    <span
      className={cn(
        "inline-flex rounded-full border px-2.5 py-0.5 font-mono text-[11px] uppercase tracking-wide",
        isGreen && "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
        isRed && "border-red-500/30 bg-red-500/10 text-red-300",
        isSky && "border-sky-500/30 bg-sky-500/10 text-sky-300",
        isMuted && "border-slate-700 bg-slate-800/60 text-slate-400",
        !isGreen && !isRed && !isSky && !isMuted && "border-amber-500/30 bg-amber-500/10 text-amber-300",
      )}
    >
      {status.replaceAll("_", " ")}
    </span>
  );
}
