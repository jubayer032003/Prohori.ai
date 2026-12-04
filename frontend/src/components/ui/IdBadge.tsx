import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { shortId } from "../../lib/format";
import { cn } from "../../lib/utils";
import { useToast } from "./toastContext";

export function IdBadge({
  id,
  keep = 12,
  onClick,
  prefix,
  className,
}: {
  id: string;
  keep?: number;
  onClick?: () => void;
  prefix?: string;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);
  const toast = useToast();

  async function copy(event: React.MouseEvent) {
    event.stopPropagation();
    try {
      await navigator.clipboard.writeText(id);
      setCopied(true);
      toast.push({ title: "Copied identifier", detail: id, tone: "info" });
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard API unavailable; ignore safely.
    }
  }

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border border-border-subtle bg-surface-secondary px-1.5 py-0.5 font-mono text-[11px] text-ink-primary",
        className,
      )}
      title={id}
    >
      {onClick ? (
        <button
          type="button"
          onClick={onClick}
          className="text-left hover:text-brand hover:underline"
        >
          {prefix ? `${prefix}: ` : ""}
          {shortId(id, keep)}
        </button>
      ) : (
        <span>
          {prefix ? `${prefix}: ` : ""}
          {shortId(id, keep)}
        </span>
      )}
      <button
        type="button"
        onClick={copy}
        aria-label={`Copy ${id}`}
        className="rounded p-0.5 text-ink-muted hover:bg-surface-elevated hover:text-ink-primary"
      >
        {copied ? <Check className="size-3 text-tone-success" /> : <Copy className="size-3" />}
      </button>
    </span>
  );
}
