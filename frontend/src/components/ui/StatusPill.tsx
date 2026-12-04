import { cn } from "../../lib/utils";
import { resolveStatusTone, type SemanticTone } from "./statusTone";

const TONE_CLASSES: Record<SemanticTone, { badge: string; dot: string }> = {
  success: {
    badge: "border-emerald-500/35 bg-emerald-500/12 text-tone-success",
    dot: "bg-tone-success",
  },
  danger: {
    badge: "border-red-500/35 bg-red-500/12 text-tone-danger",
    dot: "bg-tone-danger",
  },
  warning: {
    badge: "border-amber-500/35 bg-amber-500/12 text-tone-warning",
    dot: "bg-tone-warning",
  },
  info: {
    badge: "border-sky-500/35 bg-sky-500/12 text-tone-info",
    dot: "bg-tone-info",
  },
  neutral: {
    badge: "border-border-subtle bg-surface-secondary text-ink-secondary",
    dot: "bg-ink-muted",
  },
};

export function StatusPill({
  status,
  tone,
  className,
}: {
  status: string;
  tone?: SemanticTone;
  className?: string;
}) {
  const resolved = tone ?? resolveStatusTone(status);
  const styles = TONE_CLASSES[resolved];
  return (
    <span
      data-tone={resolved}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wide whitespace-nowrap",
        styles.badge,
        className,
      )}
    >
      <span aria-hidden="true" className={cn("size-1.5 shrink-0 rounded-full", styles.dot)} />
      <span>{status.replaceAll("_", " ")}</span>
    </span>
  );
}
