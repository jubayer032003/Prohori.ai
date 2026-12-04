import type { ReactNode } from "react";
import { AlertTriangle, Inbox, RefreshCw, ShieldAlert, WifiOff } from "lucide-react";
import { ApiError } from "../../api/client";
import { cn } from "../../lib/utils";
import { Button } from "./Button";

export function PageHeader({
  title,
  subtitle,
  actions,
  meta,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  meta?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border-subtle pb-4">
      <div className="min-w-0">
        {meta && <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-ink-secondary">{meta}</div>}
        <h1 className="text-xl font-semibold tracking-tight text-ink-primary">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-xs sm:text-sm text-ink-secondary">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  hint,
  tone = "neutral",
  onClick,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  tone?: "neutral" | "success" | "warning" | "danger" | "info";
  onClick?: () => void;
}) {
  const accent =
    tone === "success"
      ? "border-l-emerald-500"
      : tone === "danger"
        ? "border-l-red-500"
        : tone === "warning"
          ? "border-l-amber-500"
          : tone === "info"
            ? "border-l-sky-500"
            : "border-l-border-strong";

  const content = (
    <div
      className={cn(
        "flex h-full flex-col justify-between rounded-lg border border-border-subtle border-l-2 bg-surface px-4 py-3 text-left transition",
        accent,
        onClick && "cursor-pointer hover:border-border-strong hover:bg-surface-elevated",
      )}
    >
      <div>
        <div className="text-[11px] font-medium uppercase tracking-wider text-ink-muted">{label}</div>
        <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-ink-primary">{value}</div>
      </div>
      {hint && <div className="mt-1 text-[11px] text-ink-secondary">{hint}</div>}
    </div>
  );

  if (onClick) {
    return (
      <button type="button" onClick={onClick} className="h-full w-full text-left">
        {content}
      </button>
    );
  }
  return content;
}

export function SkeletonBlock({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-2.5" aria-busy="true" aria-label="Loading content">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-9 animate-pulse rounded-md border border-border-subtle/50 bg-surface-secondary/70"
        />
      ))}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border-subtle bg-surface-elevated/50 px-6 py-8 text-center">
      <Inbox className="size-6 text-ink-muted" aria-hidden="true" />
      <p className="mt-2 text-sm font-medium text-ink-primary">{title}</p>
      <p className="mt-1 max-w-md text-xs text-ink-secondary">{description}</p>
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function ErrorState({
  error,
  onRetry,
  title = "Backend request failed",
}: {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}) {
  const apiErr = error instanceof ApiError ? error : null;
  const detail =
    apiErr?.detail ?? (error instanceof Error ? error.message : "Unexpected backend error");
  const hint = apiErr?.isUnavailable
    ? "Service temporarily unavailable (HA replica transition or dependency down). Cached values, if shown above, are marked stale."
    : apiErr?.isConflict
      ? "Version or authorization conflict detected (HTTP 409). Refresh state before retrying."
      : apiErr?.isUnauthorized
        ? "Operator token required or unauthorized for this control operation."
        : apiErr?.isNetwork
          ? "Cannot reach API gateway. Verify local services are running."
          : null;

  return (
    <div
      role="alert"
      className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-red-500/35 bg-red-500/10 px-4 py-3 text-xs"
    >
      <div className="flex items-start gap-2.5">
        {apiErr?.isNetwork || apiErr?.isUnavailable ? (
          <WifiOff className="mt-0.5 size-4 shrink-0 text-tone-danger" />
        ) : (
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-tone-danger" />
        )}
        <div>
          <p className="font-semibold text-ink-primary">
            {title} {apiErr?.status ? `(HTTP ${apiErr.status})` : ""}
          </p>
          <p className="mt-0.5 text-ink-primary/90">{detail}</p>
          {hint && <p className="mt-1 text-ink-secondary">{hint}</p>}
        </div>
      </div>
      {onRetry && (
        <Button size="sm" variant="secondary" icon={<RefreshCw className="size-3" />} onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

export function StaleBanner({ message, onRefresh }: { message: string; onRefresh?: () => void }) {
  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-amber-500/35 bg-amber-500/12 px-3 py-2 text-xs text-ink-primary"
    >
      <span className="flex items-center gap-2">
        <ShieldAlert className="size-4 shrink-0 text-tone-warning" />
        <span>
          <strong>Stale / Degraded View:</strong> {message}
        </span>
      </span>
      {onRefresh && (
        <Button size="sm" variant="secondary" icon={<RefreshCw className="size-3" />} onClick={onRefresh}>
          Reconnect
        </Button>
      )}
    </div>
  );
}

export function ProvenanceBadge({ provenance }: { provenance: string }) {
  const label =
    provenance === "specification-derived"
      ? "Spec-derived fixture"
      : provenance === "local-simulated"
        ? "Simulated target"
        : provenance === "live-platform"
          ? "Live platform"
          : provenance.replaceAll("-", " ");
  return (
    <span className="inline-flex items-center rounded border border-border-subtle bg-surface-secondary px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wider text-ink-secondary">
      {label}
    </span>
  );
}
