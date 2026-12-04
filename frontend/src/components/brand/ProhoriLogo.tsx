import { cn } from "../../lib/utils";

interface ProhoriLogoProps {
  variant?: "wordmark" | "symbol" | "sidebar";
  collapsed?: boolean;
  className?: string;
}

export function ProhoriMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 36 36"
      fill="none"
      aria-hidden="true"
      className={cn("size-8 shrink-0", className)}
    >
      <path
        d="M18 3L30.5 8.1V17.1C30.5 24.7 25.1 30.9 18 33C10.9 30.9 5.5 24.7 5.5 17.1V8.1L18 3Z"
        fill="var(--bg-surface-2)"
        stroke="var(--brand)"
        strokeWidth="2"
        strokeLinejoin="round"
      />
      <path
        d="M9.5 18.2H13.4L15.7 13.4L19.1 22.9L21.7 16.3L23.4 18.2H26.5"
        stroke="var(--brand)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="26.5" cy="18.2" r="1.6" fill="var(--brand)" />
    </svg>
  );
}

export function ProhoriLogo({ variant = "wordmark", collapsed = false, className }: ProhoriLogoProps) {
  if (variant === "symbol" || collapsed) {
    return (
      <span className={cn("inline-flex items-center", className)}>
        <ProhoriMark />
      </span>
    );
  }
  return (
    <span className={cn("inline-flex items-center gap-2.5 text-left", className)}>
      <ProhoriMark className={variant === "sidebar" ? "size-8" : "size-9"} />
      <span className="min-w-0">
        <span className="block whitespace-nowrap text-sm font-semibold tracking-[0.14em] text-ink-primary">
          PROHORI<span className="text-brand">.AI</span>
        </span>
        <span className="block whitespace-nowrap text-[10px] font-medium uppercase tracking-[0.14em] text-ink-secondary">
          Observe · Reason · Protect
        </span>
      </span>
    </span>
  );
}
